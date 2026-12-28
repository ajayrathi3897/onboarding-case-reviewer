"""Compares name, date of birth and address across the case sources."""

import re
from difflib import SequenceMatcher

from app.agents.base import PROMPT_RULES, Agent
from app.contracts.models import (
    Address,
    AgentReply,
    Finding,
    IdentityInput,
    IdentityOutput,
)

SIMILARITY_THRESHOLD = 0.75


def normalise(text: str) -> str:
    """Lower-case, drop apostrophes, and turn other punctuation into spaces."""
    without_apostrophes = re.sub(r"['’]", "", text.casefold())
    return re.sub(r"[\W_]+", " ", without_apostrophes).strip()


def names_match_with_initials(first: str, second: str) -> bool:
    """Match normalised names, letting an initial stand for a middle name."""
    a, b = first.split(), second.split()
    if len(a) != len(b) or len(a) < 3 or a[0] != b[0] or a[-1] != b[-1]:
        return False
    return all(
        x == y or (min(len(x), len(y)) == 1 and x[0] == y[0])
        for x, y in zip(a[1:-1], b[1:-1])
    )


def address_matches(address: Address) -> bool | None:
    """Return None when there is no address proof to compare."""
    if not address.address_on_proof:
        return None
    # Country is left out because address proofs often do not print it.
    stated = normalise(f"{address.line1} {address.city} {address.postal_code}")
    return set(stated.split()) <= set(normalise(address.address_on_proof).split())


class IdentityAgent(Agent[IdentityInput, IdentityOutput]):
    name = "identity"
    goal = "Decide whether the case sources describe the same person."
    system_prompt = f"You verify customer identity for a bank. Goal: {goal}{PROMPT_RULES}"
    input_model = IdentityInput
    output_model = IdentityOutput

    def check(self, agent_input: IdentityInput) -> AgentReply[IdentityOutput]:
        profile, identity = agent_input.profile, agent_input.identity
        findings: list[Finding] = []

        profile_name = normalise(profile.full_name)
        document_name = normalise(identity.name_on_document)
        similarity = round(
            SequenceMatcher(None, profile_name, document_name).ratio(), 2
        )
        evidence = f"profile and document name similarity is {similarity}"

        name_match = bool(profile_name) and profile_name == document_name
        if name_match:
            confidence = 0.95
        elif agent_input.recheck:
            name_match = names_match_with_initials(profile_name, document_name)
            confidence = 0.9 if name_match else 0.8
            findings.append(
                Finding(
                    code="NAME_INITIALS_MATCH",
                    severity="LOW",
                    message="Names match when initials stand for middle names",
                    evidence=evidence,
                )
                if name_match
                else Finding(
                    code="NAME_MISMATCH",
                    severity="HIGH",
                    message="Names still do not match after a recheck",
                    evidence=evidence,
                )
            )
        elif similarity >= SIMILARITY_THRESHOLD:
            confidence = 0.55
            findings.append(
                Finding(
                    code="NAME_PARTIAL_MATCH",
                    severity="MEDIUM",
                    message="Names are similar but not equal",
                    evidence=evidence,
                )
            )
        else:
            confidence = 0.9
            findings.append(
                Finding(
                    code="NAME_MISMATCH",
                    severity="HIGH",
                    message="Names do not match",
                    evidence=evidence,
                )
            )

        dob_match = profile.date_of_birth == identity.dob_on_document
        if not dob_match:
            findings.append(
                Finding(
                    code="DOB_MISMATCH",
                    severity="HIGH",
                    message="Dates of birth do not match",
                    evidence="profile.date_of_birth differs from identity.dob_on_document",
                )
            )

        address_match = address_matches(agent_input.address)
        if address_match is False:
            findings.append(
                Finding(
                    code="ADDRESS_MISMATCH",
                    severity="HIGH",
                    message="Address does not match the address proof",
                    evidence="address differs from address.address_on_proof",
                )
            )

        return AgentReply[IdentityOutput](
            confidence=confidence,
            findings=findings,
            output=IdentityOutput(
                name_match=name_match,
                dob_match=dob_match,
                address_match=address_match,
                similarity=similarity,
            ),
        )
