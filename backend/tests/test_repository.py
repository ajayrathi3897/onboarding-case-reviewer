from concurrent.futures import ThreadPoolExecutor

import pytest

from app.contracts.models import AgentResult, Finding, GateDecision, HumanDecision
from app.db.repository import Repository
from app.db.seed import load_samples, seed_if_empty

pytestmark = pytest.mark.integration


@pytest.fixture
def run_id(repository: Repository) -> str:
    seed_if_empty(repository)
    repository.create_run("run-1", "CASE-001", "HUMAN_APPROVAL")
    return "run-1"


def test_samples_load_once(repository: Repository) -> None:
    assert seed_if_empty(repository) == 7
    assert seed_if_empty(repository) == 0
    assert len(repository.list_cases()) == 7
    for case in load_samples():
        row = repository.get_case(case.case_id)
        assert row is not None
        assert row["status"] == "NEW"
        assert row["case_data"] == case.model_dump(mode="json")


def test_schema_can_be_applied_twice(repository: Repository) -> None:
    repository.apply_schema()


def test_duplicate_case_is_not_overwritten(repository: Repository) -> None:
    case = load_samples()[0]
    assert repository.create_case(case) is True
    assert repository.create_case(case) is False


def test_run_details_round_trip(repository: Repository, run_id: str) -> None:
    failed = AgentResult(
        agent="risk",
        status="FAILED",
        confidence=0,
        findings=[Finding(code="X", severity="LOW", message="m", evidence="e")],
        output=None,
        attempts=3,
        duration_ms=5,
        error="boom",
    )
    gate = GateDecision(needs_human=True, reasons=["An agent failed"])
    repository.add_agent_execution(run_id, {"facts": 1}, failed)
    repository.set_run_recommendation(run_id, "REFER")
    repository.set_run_gate(run_id, gate)
    repository.add_human_decision(
        run_id, HumanDecision(decision="REJECT", reviewer="Test", comment="c")
    )
    repository.add_audit_event(run_id, "RUN_STARTED", "system", {"n": 1})
    repository.add_audit_event(run_id, "GATE_DECIDED", "policy", {"n": 2})

    run = repository.get_run(run_id)
    assert run is not None
    assert (run["recommendation"], run["gate"]) == ("REFER", gate.model_dump())
    execution = repository.list_agent_executions(run_id)[0]
    assert (execution["attempts"], execution["output"]) == (3, None)
    assert execution["findings"][0]["code"] == "X"
    decision = repository.get_human_decision(run_id)
    assert decision is not None and decision["decision"] == "REJECT"
    assert [e["details"]["n"] for e in repository.list_audit_events(run_id)] == [1, 2]


def test_action_is_recorded_once(repository: Repository, run_id: str) -> None:
    assert repository.record_action(run_id, "CASE-001", "APPROVED", "HUMAN") is True
    assert repository.record_action(run_id, "CASE-001", "REJECTED", "HUMAN") is False
    case = repository.get_case("CASE-001")
    action = repository.get_action(run_id)
    assert case is not None and case["status"] == "APPROVED"
    assert action is not None and action["action"] == "APPROVED"


def test_only_one_reviewer_can_claim_a_run(
    repository: Repository, run_id: str
) -> None:
    assert repository.claim_run_for_decision(run_id) is False  # still RUNNING
    repository.set_run_status(run_id, "AWAITING_REVIEW")
    with ThreadPoolExecutor(max_workers=4) as executor:
        claims = list(executor.map(repository.claim_run_for_decision, [run_id] * 4))
    assert sorted(claims) == [False, False, False, True]


def test_only_running_runs_are_failed_at_startup(
    repository: Repository, run_id: str
) -> None:
    repository.create_run("run-2", "CASE-002", "EXCEPTION_ONLY")
    repository.set_run_status("run-2", "AWAITING_REVIEW")
    assert repository.fail_interrupted_runs() == 1
    interrupted, paused = repository.get_run(run_id), repository.get_run("run-2")
    assert interrupted is not None and interrupted["status"] == "FAILED"
    assert paused is not None and paused["status"] == "AWAITING_REVIEW"
