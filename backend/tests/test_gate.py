from datetime import date, timedelta
from typing import Any

import pytest

from app.contracts.models import (
    AgentName,
    AgentResult,
    CompletenessOutput,
    Finding,
    GateDecision,
    IdentityOutput,
    RecommendationOutput,
    RiskOutput,
)
from app.policy.gate import evaluate_gate

TODAY = date.today()
OUTPUTS: dict[AgentName, Any] = {
    "completeness": CompletenessOutput(critical_missing=[], expired=[], complete=True),
    "identity": IdentityOutput(
        name_match=True, dob_match=True, address_match=True, similarity=1
    ),
    "risk": RiskOutput(score=0, level="LOW", factors=[]),
    "recommendation": RecommendationOutput(decision="APPROVE", reasons=[], summary="s"),
}


def clean_results() -> dict[AgentName, AgentResult]:
    return {
        name: AgentResult(
            agent=name,
            status="SUCCESS",
            confidence=0.85,
            findings=[],
            output=output.model_copy(deep=True),
            attempts=1,
            duration_ms=1,
        )
        for name, output in OUTPUTS.items()
    }


def gate(
    results: dict[AgentName, AgentResult], mode: Any = "EXCEPTION_ONLY", expiry: date = TODAY
) -> GateDecision:
    return evaluate_gate(mode, results, expiry, min_confidence=0.85)


def test_clean_case_passes_only_in_exception_mode() -> None:
    assert gate(clean_results()) == GateDecision(needs_human=False, reasons=[])
    assert gate(clean_results(), mode="HUMAN_APPROVAL").needs_human


@pytest.mark.parametrize("name", list(OUTPUTS))
def test_missing_failed_or_unsure_agent_needs_a_human(name: AgentName) -> None:
    results = clean_results()
    del results[name]
    assert gate(results).reasons == [f"Agent did not run: {name}"]

    results = clean_results()
    results[name].status, results[name].output = "FAILED", None
    assert gate(results).reasons == [f"Agent failed: {name}"]

    results = clean_results()
    results[name].confidence = 0.84
    assert gate(results).reasons == [f"Confidence of {name} is 0.84, below 0.85"]


@pytest.mark.parametrize("name", list(OUTPUTS))
def test_high_finding_from_any_agent_needs_a_human(name: AgentName) -> None:
    results = clean_results()
    results[name].findings = [
        Finding(code="BAD", severity="HIGH", message="m", evidence="e")
    ]
    assert gate(results).reasons == ["High severity finding: BAD"]


@pytest.mark.parametrize("decision", ["REFER", "REJECT"])
def test_only_approve_can_pass(decision: Any) -> None:
    results = clean_results()
    results["recommendation"].output.decision = decision
    assert gate(results).reasons == [f"Recommendation is {decision}"]


@pytest.mark.parametrize("level", ["MEDIUM", "HIGH"])
def test_only_low_risk_can_pass(level: Any) -> None:
    results = clean_results()
    results["risk"].output.level = level
    assert gate(results).reasons == [f"Risk level is {level}"]


def test_expired_document_or_identity_needs_a_human() -> None:
    results = clean_results()
    results["completeness"].output.expired = ["ID_PROOF"]
    assert gate(results).reasons == ["Document has expired: ID_PROOF"]

    yesterday = TODAY - timedelta(days=1)
    assert gate(clean_results(), expiry=yesterday).reasons == [
        "Identity document has expired"
    ]


def test_every_reason_is_returned() -> None:
    results = clean_results()
    results["risk"].output.level = "HIGH"
    results["recommendation"].output.decision = "REFER"
    assert len(gate(results).reasons) == 2
    assert len(gate(results, mode="HUMAN_APPROVAL").reasons) == 3
