import json
from datetime import date, timedelta
from typing import Any

import pytest

from app.agents.base import run_agent
from app.agents.completeness import CompletenessAgent
from app.agents.identity import IdentityAgent, normalise
from app.agents.recommendation import RecommendationAgent, summarise
from app.agents.risk import RiskAgent, level_for
from app.contracts.models import (
    AgentReply,
    AgentResult,
    CompletenessInput,
    CompletenessOutput,
    Document,
    Finding,
    IdentityInput,
    IdentityOutput,
    OnboardingCase,
    RecommendationInput,
    RecommendationOutput,
    RiskInput,
    RiskOutput,
)
from app.llm.mock import MockLLM
from tests.fakes import ScriptedLLM, sample

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


def codes(reply: AgentReply[Any]) -> list[tuple[str, str]]:
    return [(f.code, f.severity) for f in reply.findings]


# --- Completeness ---


def check_documents(customer_type: Any, *documents: Document) -> AgentReply[CompletenessOutput]:
    return CompletenessAgent(MockLLM()).run(
        CompletenessInput(customer_type=customer_type, documents=list(documents))
    )


def doc(type_: Any, provided: bool = True, expiry: date | None = None) -> Document:
    return Document(type=type_, provided=provided, expiry_date=expiry)


def test_individual_with_all_documents_is_complete() -> None:
    reply = check_documents(
        "INDIVIDUAL", doc("ID_PROOF"), doc("ADDRESS_PROOF"), doc("INCOME_PROOF")
    )
    assert reply.output.complete and codes(reply) == []


def test_missing_income_proof_is_low_and_not_critical() -> None:
    reply = check_documents("INDIVIDUAL", doc("ID_PROOF"), doc("ADDRESS_PROOF"))
    assert reply.output.complete
    assert codes(reply) == [("MISSING_INCOME_PROOF", "LOW")]


def test_business_also_needs_company_registration() -> None:
    documents = [doc("ID_PROOF"), doc("ADDRESS_PROOF"), doc("INCOME_PROOF")]
    reply = check_documents("BUSINESS", *documents)
    assert reply.output.critical_missing == ["COMPANY_REGISTRATION"]
    assert not reply.output.complete


def test_not_provided_and_absent_documents_are_both_missing() -> None:
    reply = check_documents("INDIVIDUAL", doc("ID_PROOF", provided=False))
    assert reply.output.critical_missing == ["ID_PROOF", "ADDRESS_PROOF"]


@pytest.mark.parametrize(
    ("expiries", "expired"),
    [([YESTERDAY], True), ([TODAY], False), ([None], False), ([YESTERDAY, None], False)],
)
def test_expired_documents(expiries: list[date | None], expired: bool) -> None:
    ids = [doc("ID_PROOF", expiry=expiry) for expiry in expiries]
    reply = check_documents("INDIVIDUAL", *ids, doc("ADDRESS_PROOF"), doc("INCOME_PROOF"))
    assert reply.output.expired == (["ID_PROOF"] if expired else [])
    assert codes(reply) == ([("EXPIRED_ID_PROOF", "MEDIUM")] if expired else [])


# --- Identity ---


def check_identity(
    case: OnboardingCase, *, recheck: bool = False
) -> AgentReply[IdentityOutput]:
    return IdentityAgent(MockLLM()).run(
        IdentityInput(
            profile=case.profile,
            identity=case.identity,
            address=case.address,
            recheck=recheck,
        )
    )


def with_names(profile_name: str, document_name: str) -> OnboardingCase:
    data = sample(1).model_dump(mode="json")
    data["profile"]["full_name"] = profile_name
    data["identity"]["name_on_document"] = document_name
    return OnboardingCase.model_validate(data)


def test_equal_names() -> None:
    reply = check_identity(sample(1))
    assert (reply.confidence, codes(reply)) == (0.95, [])
    assert reply.output.name_match and reply.output.dob_match


def test_names_equal_after_normalising() -> None:
    assert normalise("  O'Brien,  Anne-Marie ") == "obrien anne marie"
    reply = check_identity(with_names("Anne-Marie O'Brien", "ANNE MARIE  OBRIEN"))
    assert (reply.confidence, reply.output.similarity) == (0.95, 1.0)


def test_names_with_only_punctuation_never_match() -> None:
    reply = check_identity(with_names("...", "---"))
    assert not reply.output.name_match


def test_similar_names_need_a_recheck() -> None:
    reply = check_identity(sample(6))
    assert reply.output.similarity >= 0.75 and not reply.output.name_match
    assert (reply.confidence, codes(reply)) == (0.55, [("NAME_PARTIAL_MATCH", "MEDIUM")])


def test_different_name_and_dob_are_high() -> None:
    reply = check_identity(sample(3))
    assert reply.output.similarity < 0.75 and reply.confidence == 0.9
    assert codes(reply) == [("NAME_MISMATCH", "HIGH"), ("DOB_MISMATCH", "HIGH")]


def test_recheck_accepts_initials_for_middle_names() -> None:
    reply = check_identity(sample(6), recheck=True)
    assert reply.output.name_match
    assert (reply.confidence, codes(reply)) == (0.9, [("NAME_INITIALS_MATCH", "LOW")])


@pytest.mark.parametrize(
    "document_name", ["Priya T. Nair", "Priya Nair", "P. Suresh Nair", "Priya S. Nayar"]
)
def test_recheck_rejects_other_differences(document_name: str) -> None:
    reply = check_identity(with_names("Priya Suresh Nair", document_name), recheck=True)
    assert (reply.confidence, codes(reply)) == (0.8, [("NAME_MISMATCH", "HIGH")])


def test_missing_address_proof_is_not_a_mismatch() -> None:
    reply = check_identity(sample(2))
    assert (reply.output.address_match, codes(reply)) == (None, [])


def test_different_address_is_high() -> None:
    data = sample(1).model_dump(mode="json")
    data["address"]["line1"] = "114 Example Road"
    reply = check_identity(OnboardingCase.model_validate(data))
    assert codes(reply) == [("ADDRESS_MISMATCH", "HIGH")]


# --- Risk ---


def success(agent: Any, output: Any, *findings: tuple[str, Any]) -> AgentResult:
    return AgentResult(
        agent=agent,
        status="SUCCESS",
        confidence=0.95,
        findings=[
            Finding(code=code, severity=severity, message="m", evidence="e")
            for code, severity in findings
        ],
        output=output,
        attempts=1,
        duration_ms=1,
    )


def completeness_result(*expired: Any, missing: tuple[Any, ...] = ()) -> AgentResult:
    output = CompletenessOutput(
        critical_missing=list(missing), expired=list(expired), complete=not missing
    )
    return success("completeness", output)


def identity_result(*findings: tuple[str, Any]) -> AgentResult:
    output = IdentityOutput(
        name_match=True, dob_match=True, address_match=True, similarity=1
    )
    return success("identity", output, *findings)


def check_risk(
    indicators: list[str],
    completeness: AgentResult | None = None,
    identity: AgentResult | None = None,
) -> RiskOutput:
    data = sample(1).model_dump(mode="json")
    data["risk_indicators"].update(dict.fromkeys(indicators, True))
    return (
        RiskAgent(MockLLM())
        .run(
            RiskInput(
                case=OnboardingCase.model_validate(data),
                completeness=completeness or completeness_result(),
                identity=identity or identity_result(),
            )
        )
        .output
    )


@pytest.mark.parametrize(
    ("indicators", "score", "level"),
    [
        ([], 0, "LOW"),
        (["cash_intensive"], 20, "LOW"),
        (["adverse_media"], 25, "LOW"),
        (["high_risk_country"], 30, "MEDIUM"),
        (["pep"], 40, "MEDIUM"),
        (["pep", "high_risk_country"], 70, "HIGH"),
        (["sanctions_hit"], 100, "HIGH"),
        (["sanctions_hit", "pep"], 100, "HIGH"),
    ],
)
def test_risk_indicator_points(indicators: list[str], score: int, level: str) -> None:
    output = check_risk(indicators)
    assert (output.score, output.level) == (score, level)


def test_risk_points_from_other_agents() -> None:
    identity = identity_result(("A", "HIGH"), ("B", "MEDIUM"), ("C", "LOW"))
    output = check_risk([], completeness_result("ID_PROOF", "ADDRESS_PROOF"), identity)
    assert output.score == 30 + 10 + 15 + 15
    assert len(output.factors) == 4


def test_risk_level_boundaries() -> None:
    assert [level_for(s) for s in (29, 30, 59, 60)] == ["LOW", "MEDIUM", "MEDIUM", "HIGH"]


# --- Recommendation ---


def risk_result(score: int, *findings: tuple[str, Any]) -> AgentResult:
    output = RiskOutput(score=score, level=level_for(score), factors=[])
    return success("risk", output, *findings)


FAILED_RISK = AgentResult(
    agent="risk",
    status="FAILED",
    confidence=0,
    findings=[],
    output=None,
    attempts=3,
    duration_ms=1,
    error="x",
)


def recommend(*results: AgentResult, llm: Any = None) -> AgentReply[RecommendationOutput]:
    return RecommendationAgent(llm or MockLLM()).run(
        RecommendationInput(results=[summarise(r) for r in results])
    )


@pytest.mark.parametrize(
    ("results", "decision"),
    [
        ([completeness_result(), identity_result(), risk_result(0)], "APPROVE"),
        ([completeness_result(), identity_result(), risk_result(30)], "REFER"),
        ([completeness_result(), identity_result(("A", "HIGH")), risk_result(0)], "REFER"),
        ([completeness_result(), identity_result(), FAILED_RISK], "REFER"),
        ([completeness_result(missing=("ID_PROOF",)), identity_result()], "REFER"),
        ([completeness_result(), identity_result()], "REFER"),
        (
            [completeness_result(), identity_result(), risk_result(100, ("SANCTIONS_HIT", "HIGH"))],
            "REJECT",
        ),
        # Rule 1 comes before rule 2.
        (
            [
                completeness_result(missing=("ID_PROOF",)),
                identity_result(),
                risk_result(100, ("SANCTIONS_HIT", "HIGH")),
            ],
            "REFER",
        ),
    ],
)
def test_recommendation_rules(results: list[AgentResult], decision: str) -> None:
    reply = recommend(*results)
    assert reply.output.decision == decision
    assert reply.output.reasons and reply.output.summary


def test_recommendation_confidence_is_the_lowest() -> None:
    low = identity_result().model_copy(update={"confidence": 0.7})
    assert recommend(completeness_result(), low, risk_result(0)).confidence == 0.7
    assert recommend(completeness_result(), low, FAILED_RISK).confidence == 0


@pytest.mark.parametrize(
    ("score", "llm_decision", "expected"),
    [
        (0, "REFER", "REFER"),
        (0, "REJECT", "REFER"),
        (30, "APPROVE", "REFER"),
        (30, "REJECT", "REFER"),
    ],
)
def test_llm_objection_refers_but_never_loosens(
    score: int, llm_decision: str, expected: str
) -> None:
    def disagree(data: dict[str, Any]) -> str:
        output = {"decision": llm_decision, "reasons": ["r"], "summary": "LLM summary"}
        return json.dumps({**data["facts"], "output": output})

    reply = recommend(
        completeness_result(), identity_result(), risk_result(score), llm=ScriptedLLM(disagree)
    )
    assert reply.output.decision == expected
    # The LLM's explanation is used only when its objection was accepted.
    assert (reply.output.summary == "LLM summary") == (score == 0)


def test_recommendation_prompt_has_no_personal_data() -> None:
    case = sample(3)
    identity = run_agent(
        IdentityAgent(MockLLM()),
        IdentityInput(profile=case.profile, identity=case.identity, address=case.address),
    )
    identity.findings[0].evidence = f"{case.profile.full_name} leaked by an LLM"
    llm = ScriptedLLM(lambda data: json.dumps(data["facts"]))
    recommend(completeness_result(), identity, risk_result(60), llm=llm)
    prompt = llm.calls[0][1]
    for value in ("Marchetti", "Kowalczuk", "1985-11-21", case.address.line1):
        assert value not in prompt
