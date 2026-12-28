import type {
  AgentName,
  CaseStatus,
  Recommendation,
  ReviewerDecision,
  RunMode,
  RunStatus,
  Severity,
} from './types';

export type Tone = 'good' | 'warning' | 'bad' | 'neutral';

interface Label {
  text: string;
  tone: Tone;
}

export const RUN_STATUS: Record<RunStatus, Label> = {
  RUNNING: { text: 'Running', tone: 'neutral' },
  AWAITING_REVIEW: { text: 'Awaiting review', tone: 'warning' },
  COMPLETED: { text: 'Completed', tone: 'good' },
  FAILED: { text: 'Failed', tone: 'bad' },
};

export const CASE_STATUS: Record<CaseStatus, Label> = {
  NEW: { text: 'New', tone: 'neutral' },
  APPROVED: { text: 'Approved', tone: 'good' },
  REJECTED: { text: 'Rejected', tone: 'bad' },
  INFO_REQUESTED: { text: 'Info requested', tone: 'warning' },
};

export const RUN_MODE: Record<RunMode, string> = {
  EXCEPTION_ONLY: 'Exception only',
  HUMAN_APPROVAL: 'Human approval',
};

export const DECISION: Record<ReviewerDecision, string> = {
  APPROVE: 'Approve',
  REJECT: 'Reject',
  REQUEST_INFO: 'Request info',
};

export const AGENT: Record<AgentName, string> = {
  completeness: 'Completeness',
  identity: 'Identity',
  risk: 'Risk',
  recommendation: 'Recommendation',
};

export const SEVERITY_TONE: Record<Severity, Tone> = {
  LOW: 'neutral',
  MEDIUM: 'warning',
  HIGH: 'bad',
};

export const RECOMMENDATION_TONE: Record<Recommendation, Tone> = {
  APPROVE: 'good',
  REFER: 'warning',
  REJECT: 'bad',
};

/** Turn a code such as "ID_PROOF" into "ID proof". */
export function words(code: string): string {
  const text = code
    .replaceAll('_', ' ')
    .toLowerCase()
    .replace(/^id\b/, 'ID')
    .replace(/^pep$/, 'PEP');
  return text.charAt(0).toUpperCase() + text.slice(1);
}
