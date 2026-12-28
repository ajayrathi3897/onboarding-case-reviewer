"""Full API flow on a temporary schema, including server restarts."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.fakes import sample

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("sleeps")]

StartServer = Callable[[], TestClient]


@pytest.fixture
def server(db_url: str, monkeypatch: pytest.MonkeyPatch) -> StartServer:
    """Each `with server() as client` starts and stops the whole application."""
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("ALLOW_SIMULATED_FAILURES", "true")
    return lambda: TestClient(app)


def start(client: TestClient, case_id: str, mode: str = "EXCEPTION_ONLY") -> str:
    response = client.post(f"/api/cases/{case_id}/runs", json={"mode": mode})
    assert response.status_code == 202
    return response.json()["run_id"]


def get_run(client: TestClient, run_id: str) -> dict[str, Any]:
    return client.get(f"/api/runs/{run_id}").json()


def decide(client: TestClient, run_id: str, decision: str, comment: str = "c") -> int:
    body = {"decision": decision, "reviewer": "Test Reviewer", "comment": comment}
    return client.post(f"/api/runs/{run_id}/decision", json=body).status_code


def test_paused_run_survives_a_restart(server: StartServer) -> None:
    with server() as client:
        run_id = start(client, "CASE-007")
        before = get_run(client, run_id)
        assert (before["status"], before["action"]) == ("AWAITING_REVIEW", None)

    with server() as client:
        assert get_run(client, run_id) == before
        assert client.get("/api/cases/CASE-007").json()["latest_run_id"] == run_id
        assert decide(client, run_id, "REJECT") == 202
        after = get_run(client, run_id)
        assert after["status"] == "COMPLETED"
        assert (after["action"]["action"], after["action"]["decided_by"]) == (
            "REJECTED",
            "HUMAN",
        )
        assert after["agent_results"] == before["agent_results"]
        assert client.get("/api/cases/CASE-007").json()["status"] == "REJECTED"


def test_audit_trail_covers_every_step(server: StartServer) -> None:
    with server() as client:
        run_id = start(client, "CASE-006", "HUMAN_APPROVAL")
        decide(client, run_id, "APPROVE")
        trail = get_run(client, run_id)["audit_trail"]
    events = [(e["event_type"], e["actor"]) for e in trail]
    # These two agents run in parallel, so either can finish first.
    assert sorted(events[1:3]) == [
        ("AGENT_FINISHED", "completeness"),
        ("AGENT_FINISHED", "identity"),
    ]
    assert [events[0], *events[3:]] == [
        ("RUN_STARTED", "system"),
        ("SUPERVISOR_ROUTED", "supervisor"),
        ("AGENT_FINISHED", "identity"),
        ("SUPERVISOR_ROUTED", "supervisor"),
        ("AGENT_FINISHED", "risk"),
        ("SUPERVISOR_ROUTED", "supervisor"),
        ("AGENT_FINISHED", "recommendation"),
        ("GATE_DECIDED", "policy_gate"),
        ("HUMAN_DECIDED", "Test Reviewer"),
        ("ACTION_EXECUTED", "action"),
    ]


def test_clean_case_completes_without_a_human(server: StartServer) -> None:
    with server() as client:
        run = get_run(client, start(client, "CASE-001"))
    assert (run["status"], run["human_decision"]) == ("COMPLETED", None)
    assert run["action"]["decided_by"] == "POLICY"


def test_second_decision_is_a_conflict(server: StartServer) -> None:
    with server() as client:
        run_id = start(client, "CASE-007")
        assert decide(client, run_id, "REJECT") == 202
        assert decide(client, run_id, "APPROVE") == 409
        assert client.get("/api/cases/CASE-007").json()["status"] == "REJECTED"


@pytest.mark.parametrize(
    ("case_id", "decision", "comment", "status"),
    [
        ("CASE-007", "REJECT", "", 202),
        ("CASE-007", "APPROVE", "", 422),
        ("CASE-007", "APPROVE", "   ", 422),
        ("CASE-007", "REQUEST_INFO", "", 422),
        ("CASE-004", "APPROVE", "", 422),
        ("CASE-004", "APPROVE", "Checked by hand", 202),
    ],
)
def test_comment_is_required_when_disagreeing(
    server: StartServer, case_id: str, decision: str, comment: str, status: int
) -> None:
    with server() as client:
        run_id = start(client, case_id)
        assert decide(client, run_id, decision, comment) == status
        expected = "COMPLETED" if status == 202 else "AWAITING_REVIEW"
        assert get_run(client, run_id)["status"] == expected


def test_create_case(server: StartServer) -> None:
    case = sample(1).model_dump(mode="json")
    with server() as client:
        assert client.post("/api/cases", json=case).status_code == 409
        response = client.post("/api/cases", json={**case, "case_id": "CASE-100"})
        assert (response.status_code, response.json()["status"]) == (201, "NEW")
        assert client.post("/api/cases", json={"case_id": "X"}).status_code == 422
        assert len(client.get("/api/cases").json()) == 8


def test_unknown_ids_and_modes(server: StartServer) -> None:
    body = {"mode": "EXCEPTION_ONLY"}
    with server() as client:
        assert client.get("/api/cases/nope").status_code == 404
        assert client.get("/api/runs/nope").status_code == 404
        assert client.post("/api/cases/nope/runs", json=body).status_code == 404
        assert decide(client, "nope", "APPROVE") == 404
        bad = client.post("/api/cases/CASE-001/runs", json={"mode": "AUTO"})
        assert bad.status_code == 422
