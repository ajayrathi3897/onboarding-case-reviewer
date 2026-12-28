"""Every Pydantic model shared between the layers."""

from datetime import date
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

CustomerType = Literal["INDIVIDUAL", "BUSINESS"]
DocumentType = Literal[
    "ID_PROOF", "ADDRESS_PROOF", "INCOME_PROOF", "COMPANY_REGISTRATION"
]
AgentName = Literal["completeness", "identity", "risk", "recommendation"]
AgentStatus = Literal["SUCCESS", "FAILED"]
Severity = Literal["LOW", "MEDIUM", "HIGH"]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]
Recommendation = Literal["APPROVE", "REJECT", "REFER"]
ReviewerDecision = Literal["APPROVE", "REJECT", "REQUEST_INFO"]

RunMode = Literal["HUMAN_APPROVAL", "EXCEPTION_ONLY"]
RunStatus = Literal["RUNNING", "AWAITING_REVIEW", "COMPLETED", "FAILED"]
CaseStatus = Literal["NEW", "APPROVED", "REJECTED", "INFO_REQUESTED"]
CaseAction = Literal["APPROVED", "REJECTED", "INFO_REQUESTED"]
DecidedBy = Literal["POLICY", "HUMAN"]
AuditEventType = Literal[
    "RUN_STARTED",
    "AGENT_FINISHED",
    "SUPERVISOR_ROUTED",
    "GATE_DECIDED",
    "HUMAN_DECIDED",
    "ACTION_EXECUTED",
]

NonEmptyStr = Annotated[str, Field(min_length=1)]
# Case ids appear in URLs, so only URL-safe characters are allowed.
CaseId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
FindingCode = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{0,63}$")]
Confidence = Annotated[float, Field(ge=0, le=1)]


class Contract(BaseModel):
    """Base for all contracts: unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --- Onboarding case -------------------------------------------------------


class Profile(Contract):
    full_name: NonEmptyStr
    date_of_birth: date
    nationality: NonEmptyStr
    email: NonEmptyStr
    phone: NonEmptyStr


class Identity(Contract):
    document_type: NonEmptyStr
    document_number: NonEmptyStr
    name_on_document: NonEmptyStr
    dob_on_document: date
    expiry_date: date


class Address(Contract):
    line1: NonEmptyStr
    city: NonEmptyStr
    country: NonEmptyStr
    postal_code: NonEmptyStr
    address_on_proof: str | None = None


class Employment(Contract):
    status: NonEmptyStr
    employer_or_company: str
    industry: str
    annual_income: Annotated[float, Field(ge=0)]


class Document(Contract):
    type: DocumentType
    provided: bool
    expiry_date: date | None = None


class RiskIndicators(Contract):
    pep: bool
    sanctions_hit: bool
    high_risk_country: bool
    cash_intensive: bool
    adverse_media: bool


class OnboardingCase(Contract):
    case_id: CaseId
    customer_type: CustomerType
    profile: Profile
    identity: Identity
    address: Address
    employment: Employment
    documents: list[Document]
    risk_indicators: RiskIndicators
    # Demo only. Ignored unless ALLOW_SIMULATED_FAILURES=true.
    simulate_failure: AgentName | None = None


# --- Agent outputs ---------------------------------------------------------


class Finding(Contract):
    code: FindingCode
    severity: Severity
    message: NonEmptyStr
    evidence: str


class CompletenessOutput(Contract):
    critical_missing: list[DocumentType]
    expired: list[DocumentType]
    complete: bool


class IdentityOutput(Contract):
    name_match: bool
    dob_match: bool
    # None when there is no address proof to compare: that is not a mismatch.
    address_match: bool | None
    similarity: Annotated[float, Field(ge=0, le=1)]


class RiskOutput(Contract):
    score: Annotated[int, Field(ge=0, le=100)]
    level: RiskLevel
    factors: list[str]


class RecommendationOutput(Contract):
    decision: Recommendation
    reasons: list[str]
    summary: NonEmptyStr


AgentOutput = CompletenessOutput | IdentityOutput | RiskOutput | RecommendationOutput


class AgentResult(Contract):
    agent: AgentName
    status: AgentStatus
    confidence: Confidence
    findings: list[Finding]
    output: AgentOutput | None
    attempts: Annotated[int, Field(ge=1)]
    duration_ms: Annotated[int, Field(ge=0)]
    error: str | None = None


OutputT = TypeVar("OutputT", bound=Contract)


class AgentReply(Contract, Generic[OutputT]):
    """What an agent concludes. LLM replies are validated against this."""

    confidence: Confidence
    findings: list[Finding]
    output: OutputT


# --- Agent inputs ----------------------------------------------------------


class CompletenessInput(Contract):
    customer_type: CustomerType
    documents: list[Document]


class IdentityInput(Contract):
    profile: Profile
    identity: Identity
    address: Address
    recheck: bool = False


class RiskInput(Contract):
    case: OnboardingCase
    completeness: AgentResult
    identity: AgentResult


class FindingSummary(Contract):
    code: FindingCode
    severity: Severity


class AgentSummary(Contract):
    """An agent result without free text, so it carries no personal data."""

    agent: AgentName
    status: AgentStatus
    confidence: Confidence
    findings: list[FindingSummary]
    output: AgentOutput | None


class RecommendationInput(Contract):
    results: Annotated[list[AgentSummary], Field(min_length=1)]


# --- Decisions -------------------------------------------------------------


class GateDecision(Contract):
    needs_human: bool
    reasons: list[str]


class StartRunRequest(Contract):
    mode: RunMode


class HumanDecision(Contract):
    decision: ReviewerDecision
    reviewer: NonEmptyStr
    # Required when the reviewer disagrees with the AI recommendation. The API
    # checks that, because this model does not know the recommendation.
    comment: str = ""
