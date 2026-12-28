from datetime import date

import pytest
from pydantic import ValidationError

from app.contracts.models import AgentResult, OnboardingCase, RiskOutput
from app.db.seed import load_samples


def test_all_seven_samples_validate() -> None:
    samples = load_samples()
    assert [case.case_id for case in samples] == [f"CASE-00{n}" for n in range(1, 8)]


def test_sample_documents_are_not_expired() -> None:
    for case in load_samples():
        dates = [case.identity.expiry_date, *(d.expiry_date for d in case.documents)]
        assert all(d > date.today() for d in dates if d is not None), case.case_id


def test_unknown_field_is_rejected() -> None:
    data = load_samples()[0].model_dump(mode="json")
    with pytest.raises(ValidationError, match="Extra inputs"):
        OnboardingCase.model_validate({**data, "approved": True})


def test_unknown_fixed_value_is_rejected() -> None:
    data = load_samples()[0].model_dump(mode="json")
    with pytest.raises(ValidationError, match="customer_type"):
        OnboardingCase.model_validate({**data, "customer_type": "CHARITY"})


def test_agent_result_keeps_its_output_type_after_a_round_trip() -> None:
    result = AgentResult(
        agent="risk",
        status="SUCCESS",
        confidence=0.9,
        findings=[],
        output=RiskOutput(score=10, level="LOW", factors=[]),
        attempts=1,
        duration_ms=1,
    )
    restored = AgentResult.model_validate(result.model_dump(mode="json"))
    assert restored == result
    assert isinstance(restored.output, RiskOutput)
