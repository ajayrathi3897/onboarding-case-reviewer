import type {
  CaseDetail,
  CaseSummary,
  DecisionRequest,
  Run,
  RunMode,
} from './types';

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
const TIMEOUT_MS = 10_000;

/** An error with a message that can be shown to the user. */
class ApiError extends Error {}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong';
}

/** FastAPI sends `detail` as text, or as a list of validation errors. */
function describeFailure(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return (detail as { loc: (string | number)[]; msg: string }[])
      .map(({ loc, msg }) => `${loc.slice(1).join('.')}: ${msg}`)
      .join('\n');
  }
  return `The server answered with error ${status}`;
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api${path}`, {
      signal: AbortSignal.timeout(TIMEOUT_MS),
      ...(body !== undefined && {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    });
  } catch {
    throw new ApiError(`Cannot reach the server at ${API_URL}`);
  }
  let json: unknown;
  try {
    json = await response.json();
  } catch {
    throw new ApiError('The server sent an unreadable answer');
  }
  if (!response.ok) throw new ApiError(describeFailure(json, response.status));
  return json as T;
}

export const listCases = () => request<CaseSummary[]>('/cases');

export const getCase = (id: string) =>
  request<CaseDetail>(`/cases/${encodeURIComponent(id)}`);

/** Create a case from pasted JSON text. */
export async function createCase(text: string): Promise<CaseDetail> {
  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch (error) {
    throw new ApiError(`This is not valid JSON: ${(error as Error).message}`);
  }
  return request<CaseDetail>('/cases', body);
}

export const startRun = (caseId: string, mode: RunMode) =>
  request<{ run_id: string }>(`/cases/${encodeURIComponent(caseId)}/runs`, {
    mode,
  });

export const getRun = (id: string) => request<Run>(`/runs/${id}`);

export const decideRun = (id: string, decision: DecisionRequest) =>
  request<{ run_id: string }>(`/runs/${id}/decision`, decision);
