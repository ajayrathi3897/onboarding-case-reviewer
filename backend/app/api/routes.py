"""HTTP routes."""

from typing import Any
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from app.contracts.models import (
    HumanDecision,
    OnboardingCase,
    Recommendation,
    StartRunRequest,
)
from app.db.pool import database_is_healthy
from app.db.repository import Repository, Row
from app.graph.runner import Runner

router = APIRouter(prefix="/api")


def get_repository(request: Request) -> Repository:
    return request.app.state.repository


def get_runner(request: Request) -> Runner:
    return request.app.state.runner


def find_case(request: Request, case_id: str) -> Row:
    case = get_repository(request).get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


def find_run(request: Request, run_id: str) -> Row:
    run = get_repository(request).get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


def disagrees(decision: HumanDecision, recommendation: Recommendation | None) -> bool:
    """A referral has no matching human decision, so it always counts."""
    return decision.decision != recommendation


@router.get("/health")
def health(request: Request) -> dict[str, str]:
    if not database_is_healthy(request.app.state.pool):
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ok", "database": "ok"}


@router.get("/cases")
def list_cases(request: Request) -> list[Row]:
    return get_repository(request).list_cases()


@router.post("/cases", status_code=201)
def create_case(request: Request, case: OnboardingCase) -> Row:
    if not get_repository(request).create_case(case):
        raise HTTPException(status_code=409, detail="A case with this id already exists")
    return find_case(request, case.case_id)


@router.get("/cases/{case_id}")
def get_case(request: Request, case_id: str) -> Row:
    return find_case(request, case_id)


@router.post("/cases/{case_id}/runs", status_code=202)
def start_run(
    request: Request, case_id: str, body: StartRunRequest, background: BackgroundTasks
) -> dict[str, str]:
    case = OnboardingCase.model_validate(find_case(request, case_id)["case_data"])
    run_id = str(uuid4())
    repository = get_repository(request)
    repository.create_run(run_id, case_id, body.mode)
    background.add_task(get_runner(request).start, run_id, case, body.mode)
    return {"run_id": run_id}


@router.get("/runs/{run_id}")
def get_run(request: Request, run_id: str) -> dict[str, Any]:
    run = find_run(request, run_id)
    repository = get_repository(request)
    return {
        **run,
        "agent_results": repository.list_agent_executions(run_id),
        "human_decision": repository.get_human_decision(run_id),
        "action": repository.get_action(run_id),
        "audit_trail": repository.list_audit_events(run_id),
    }


@router.post("/runs/{run_id}/decision", status_code=202)
def decide_run(
    request: Request, run_id: str, decision: HumanDecision, background: BackgroundTasks
) -> dict[str, str]:
    run = find_run(request, run_id)
    not_waiting = HTTPException(
        status_code=409, detail="This run is not waiting for a decision"
    )
    if run["status"] != "AWAITING_REVIEW":
        raise not_waiting
    if disagrees(decision, run["recommendation"]) and not decision.comment:
        raise HTTPException(
            status_code=422,
            detail="A comment is required when you disagree with the recommendation",
        )
    # The check above can be out of date. This atomic claim is what decides.
    if not get_repository(request).submit_human_decision(run_id, decision):
        raise not_waiting
    background.add_task(get_runner(request).resume, run_id, decision)
    return {"run_id": run_id}
