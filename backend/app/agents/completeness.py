"""Checks that the required documents are present and in date."""

from datetime import date

from app.agents.base import PROMPT_RULES, Agent
from app.contracts.models import (
    AgentReply,
    CompletenessInput,
    CompletenessOutput,
    CustomerType,
    DocumentType,
    Finding,
)

CRITICAL_DOCUMENTS: dict[CustomerType, tuple[DocumentType, ...]] = {
    "INDIVIDUAL": ("ID_PROOF", "ADDRESS_PROOF"),
    "BUSINESS": ("ID_PROOF", "ADDRESS_PROOF", "COMPANY_REGISTRATION"),
}
ALL_DOCUMENTS: tuple[DocumentType, ...] = (
    "ID_PROOF",
    "ADDRESS_PROOF",
    "INCOME_PROOF",
    "COMPANY_REGISTRATION",
)
CONFIDENCE = 0.95


class CompletenessAgent(Agent[CompletenessInput, CompletenessOutput]):
    name = "completeness"
    goal = "Find missing or expired onboarding documents."
    system_prompt = f"You review bank onboarding documents. Goal: {goal}{PROMPT_RULES}"
    input_model = CompletenessInput
    output_model = CompletenessOutput

    def check(self, agent_input: CompletenessInput) -> AgentReply[CompletenessOutput]:
        today = date.today()
        critical = CRITICAL_DOCUMENTS[agent_input.customer_type]
        critical_missing: list[DocumentType] = []
        expired: list[DocumentType] = []
        findings: list[Finding] = []

        for doc_type in ALL_DOCUMENTS:
            provided = [
                d for d in agent_input.documents if d.type == doc_type and d.provided
            ]
            if not provided:
                if doc_type in critical:
                    critical_missing.append(doc_type)
                    findings.append(
                        Finding(
                            code=f"MISSING_{doc_type}",
                            severity="HIGH",
                            message=f"Required document is missing: {doc_type}",
                            evidence=f"No provided document of type {doc_type}",
                        )
                    )
                elif doc_type == "INCOME_PROOF":
                    findings.append(
                        Finding(
                            code="MISSING_INCOME_PROOF",
                            severity="LOW",
                            message="Income proof was not provided",
                            evidence="No provided document of type INCOME_PROOF",
                        )
                    )
            # A document type is expired only if no provided copy is still valid.
            elif all(d.expiry_date and d.expiry_date < today for d in provided):
                expired.append(doc_type)
                findings.append(
                    Finding(
                        code=f"EXPIRED_{doc_type}",
                        severity="MEDIUM",
                        message=f"Document has expired: {doc_type}",
                        evidence=f"Expiry date of {doc_type} is before {today}",
                    )
                )

        return AgentReply[CompletenessOutput](
            confidence=CONFIDENCE,
            findings=findings,
            output=CompletenessOutput(
                critical_missing=critical_missing,
                expired=expired,
                complete=not critical_missing,
            ),
        )
