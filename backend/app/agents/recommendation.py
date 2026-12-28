"""Combines all agent results into one explained recommendation."""

from app.agents.base import PROMPT_RULES, Agent
from app.contracts.models import (
    AgentReply,
    AgentResult,
    AgentSummary,
    CompletenessOutput,
    FindingSummary,
    Recommendation,
    RecommendationInput,
    RecommendationOutput,
    RiskOutput,
)

SUMMARIES: dict[Recommendation, str] = {
    "APPROVE": "No blocking issue was found and risk is low. Approval is recommended.",
    "REFER": "The case needs human judgement before a decision is made.",
    "REJECT": "The case has a sanctions hit. Rejection is recommended.",
}


def summarise(result: AgentResult) -> AgentSummary:
    """Drop free text, which could contain personal data."""
    return AgentSummary(
        agent=result.agent,
        status=result.status,
        confidence=result.confidence,
        findings=[
            FindingSummary(code=f.code, severity=f.severity) for f in result.findings
        ],
        output=result.output,
    )


def decide(results: list[AgentSummary]) -> tuple[Recommendation, list[str]]:
    """Apply the recommendation rules in order."""
    by_agent = {result.agent: result for result in results}
    findings = [finding for result in results for finding in result.findings]

    blockers = [f"Agent failed: {r.agent}" for r in results if r.status == "FAILED"]
    completeness = by_agent.get("completeness")
    if completeness and isinstance(completeness.output, CompletenessOutput):
        blockers += [
            f"Critical document missing: {doc_type}"
            for doc_type in completeness.output.critical_missing
        ]
    if blockers:
        return "REFER", blockers

    if any(finding.code == "SANCTIONS_HIT" for finding in findings):
        return "REJECT", ["Sanctions hit"]

    reasons: list[str] = []
    risk = by_agent.get("risk")
    if risk is None or not isinstance(risk.output, RiskOutput):
        reasons.append("Risk was not assessed")
    elif risk.output.level != "LOW":
        reasons.append(f"Risk is {risk.output.level} (score {risk.output.score})")
    reasons += [f"High severity finding: {f.code}" for f in findings if f.severity == "HIGH"]
    if reasons:
        return "REFER", reasons

    return "APPROVE", ["No critical document missing, no high severity finding, risk is LOW"]


class RecommendationAgent(Agent[RecommendationInput, RecommendationOutput]):
    name = "recommendation"
    goal = "Recommend APPROVE, REJECT or REFER and explain why."
    system_prompt = f"You advise bank onboarding reviewers. Goal: {goal}{PROMPT_RULES}"
    input_model = RecommendationInput
    output_model = RecommendationOutput

    def check(
        self, agent_input: RecommendationInput
    ) -> AgentReply[RecommendationOutput]:
        decision, reasons = decide(agent_input.results)
        return AgentReply[RecommendationOutput](
            confidence=min(result.confidence for result in agent_input.results),
            findings=[],
            output=RecommendationOutput(
                decision=decision, reasons=reasons, summary=SUMMARIES[decision]
            ),
        )

    def guard_output(
        self, facts: RecommendationOutput, reply: RecommendationOutput
    ) -> RecommendationOutput:
        """The LLM may explain. If it objects to an approval, the case is referred."""
        if facts.decision == "APPROVE" and reply.decision != "APPROVE":
            return reply.model_copy(update={"decision": "REFER"})
        if reply.decision == facts.decision:
            return facts.model_copy(update={"summary": reply.summary})
        return facts
