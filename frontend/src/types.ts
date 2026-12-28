/** Types for the API, matching backend/app/contracts/models.py. */

export type RunMode = 'EXCEPTION_ONLY' | 'HUMAN_APPROVAL';
export type RunStatus = 'RUNNING' | 'AWAITING_REVIEW' | 'COMPLETED' | 'FAILED';
export type CaseStatus = 'NEW' | 'APPROVED' | 'REJECTED' | 'INFO_REQUESTED';
export type Severity = 'LOW' | 'MEDIUM' | 'HIGH';
export type Recommendation = 'APPROVE' | 'REJECT' | 'REFER';
export type ReviewerDecision = 'APPROVE' | 'REJECT' | 'REQUEST_INFO';
export type AgentName = 'completeness' | 'identity' | 'risk' | 'recommendation';

export interface CaseSummary {
  id: string;
  full_name: string;
  customer_type: 'INDIVIDUAL' | 'BUSINESS';
  status: CaseStatus;
  latest_run_status: RunStatus | null;
}

export interface CaseDocument {
  type: string;
  provided: boolean;
  expiry_date: string | null;
}

export interface CaseDetail {
  id: string;
  status: CaseStatus;
  latest_run_id: string | null;
  case_data: {
    customer_type: 'INDIVIDUAL' | 'BUSINESS';
    profile: { full_name: string; date_of_birth: string; nationality: string };
    identity: {
      document_type: string;
      name_on_document: string;
      dob_on_document: string;
      expiry_date: string;
    };
    address: {
      line1: string;
      city: string;
      postal_code: string;
      country: string;
      address_on_proof: string | null;
    };
    employment: { status: string; employer_or_company: string; industry: string };
    documents: CaseDocument[];
    risk_indicators: Record<string, boolean>;
    simulate_failure: AgentName | null;
  };
}

export interface Finding {
  code: string;
  severity: Severity;
  message: string;
  evidence: string;
}

interface Result<Name extends AgentName, Output> {
  id: number;
  agent: Name;
  status: 'SUCCESS' | 'FAILED';
  attempts: number;
  confidence: number;
  findings: Finding[];
  error: string | null;
  output: Output | null;
}

export type AgentResult =
  | Result<'completeness', unknown>
  | Result<'identity', unknown>
  | Result<'risk', { score: number; level: Severity }>
  | Result<
      'recommendation',
      { decision: Recommendation; reasons: string[]; summary: string }
    >;

interface Event<Type extends string, Details> {
  id: number;
  event_type: Type;
  actor: string;
  created_at: string;
  details: Details;
}

export type AuditEvent =
  | Event<'RUN_STARTED', { mode: RunMode }>
  | Event<
      'AGENT_FINISHED',
      { status: 'SUCCESS' | 'FAILED'; attempts: number; duration_ms: number }
    >
  | Event<'SUPERVISOR_ROUTED', { next: string; reason: string }>
  | Event<'GATE_DECIDED', { needs_human: boolean }>
  | Event<'HUMAN_DECIDED', { decision: ReviewerDecision }>
  | Event<'ACTION_EXECUTED', { action: CaseStatus }>;

export interface Run {
  id: string;
  status: RunStatus;
  error: string | null;
  gate: { needs_human: boolean; reasons: string[] } | null;
  agent_results: AgentResult[];
  human_decision: {
    decision: ReviewerDecision;
    reviewer: string;
    comment: string;
  } | null;
  action: { action: CaseStatus; decided_by: 'POLICY' | 'HUMAN' } | null;
  audit_trail: AuditEvent[];
}

export interface DecisionRequest {
  decision: ReviewerDecision;
  reviewer: string;
  comment: string;
}
