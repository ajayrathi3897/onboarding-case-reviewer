"""Scores the risk of a case using a fixed points table."""

from app.agents.base import PROMPT_RULES, Agent
from app.contracts.models import (
    AgentReply,
    CompletenessOutput,
    Finding,
    RiskInput,
    RiskLevel,
    RiskOutput,
    Severity,
)

INDICATOR_POINTS: dict[str, int] = {
    "sanctions_hit": 100,
    "pep": 40,
    "high_risk_country": 30,
    "adverse_media": 25,
    "cash_intensive": 20,
}
IDENTITY_FINDING_POINTS: dict[Severity, int] = {"HIGH": 30, "MEDIUM": 10, "LOW": 0}
EXPIRED_DOCUMENT_POINTS = 15
MAX_SCORE = 100
CONFIDENCE = 0.95


def level_for(score: int) -> RiskLevel:
    if score >= 60:
        return "HIGH"
    return "MEDIUM" if score >= 30 else "LOW"


class RiskAgent(Agent[RiskInput, RiskOutput]):
    name = "risk"
    goal = "Score the financial crime risk of the case."
    system_prompt = f"You assess onboarding risk for a bank. Goal: {goal}{PROMPT_RULES}"
    input_model = RiskInput
    output_model = RiskOutput

    def check(self, agent_input: RiskInput) -> AgentReply[RiskOutput]:
        score = 0
        factors: list[str] = []
        findings: list[Finding] = []

        for indicator, points in INDICATOR_POINTS.items():
            if getattr(agent_input.case.risk_indicators, indicator):
                score += points
                factors.append(f"{indicator.upper()} (+{points})")
                findings.append(
                    Finding(
                        code=indicator.upper(),
                        severity=level_for(points),
                        message=f"Risk indicator is set: {indicator}",
                        evidence=f"risk_indicators.{indicator} is true",
                    )
                )

        for finding in agent_input.identity.findings:
            points = IDENTITY_FINDING_POINTS[finding.severity]
            if points:
                score += points
                factors.append(f"{finding.code} (+{points})")

        completeness = agent_input.completeness.output
        if isinstance(completeness, CompletenessOutput):
            for doc_type in completeness.expired:
                score += EXPIRED_DOCUMENT_POINTS
                factors.append(f"EXPIRED_{doc_type} (+{EXPIRED_DOCUMENT_POINTS})")

        score = min(score, MAX_SCORE)
        return AgentReply[RiskOutput](
            confidence=CONFIDENCE,
            findings=findings,
            output=RiskOutput(score=score, level=level_for(score), factors=factors),
        )
