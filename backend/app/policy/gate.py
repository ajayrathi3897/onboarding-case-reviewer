"""Decides whether a human must review the case. Pure Python, no LLM."""

from datetime import date

from app.contracts.models import (
    AgentName,
    AgentResult,
    CompletenessOutput,
    GateDecision,
    RecommendationOutput,
    RiskOutput,
    RunMode,
)

REQUIRED_AGENTS: tuple[AgentName, ...] = (
    "completeness",
    "identity",
    "risk",
    "recommendation",
)


def find_exceptions(
    results: dict[AgentName, AgentResult],
    identity_expiry_date: date,
    min_confidence: float,
) -> list[str]:
    """Return every reason why the case cannot be approved automatically."""
    reasons: list[str] = []

    for name in REQUIRED_AGENTS:
        result = results.get(name)
        if result is None:
            reasons.append(f"Agent did not run: {name}")
        elif result.status == "FAILED":
            reasons.append(f"Agent failed: {name}")
        elif result.confidence < min_confidence:
            reasons.append(
                f"Confidence of {name} is {result.confidence:.2f},"
                f" below {min_confidence:.2f}"
            )

    recommendation = results.get("recommendation")
    if recommendation and isinstance(recommendation.output, RecommendationOutput):
        if recommendation.output.decision != "APPROVE":
            reasons.append(f"Recommendation is {recommendation.output.decision}")

    risk = results.get("risk")
    if risk and isinstance(risk.output, RiskOutput) and risk.output.level != "LOW":
        reasons.append(f"Risk level is {risk.output.level}")

    for name in REQUIRED_AGENTS:
        result = results.get(name)
        if result:
            reasons += [
                f"High severity finding: {finding.code}"
                for finding in result.findings
                if finding.severity == "HIGH"
            ]

    completeness = results.get("completeness")
    if completeness and isinstance(completeness.output, CompletenessOutput):
        reasons += [
            f"Document has expired: {doc_type}"
            for doc_type in completeness.output.expired
        ]
    if identity_expiry_date < date.today():
        reasons.append("Identity document has expired")

    return reasons


def evaluate_gate(
    mode: RunMode,
    results: dict[AgentName, AgentResult],
    identity_expiry_date: date,
    min_confidence: float,
) -> GateDecision:
    exceptions = find_exceptions(results, identity_expiry_date, min_confidence)
    if mode == "EXCEPTION_ONLY":
        return GateDecision(needs_human=bool(exceptions), reasons=exceptions)
    return GateDecision(
        needs_human=True, reasons=["Human approval mode is on", *exceptions]
    )
