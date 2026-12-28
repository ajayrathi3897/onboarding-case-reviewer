import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import sampleCase from '../../samples/case-007.json';
import { App } from './App';
import type { RunStatus } from './types';

/** A tiny in-memory server for one case. */
class FakeServer {
  offline = false;
  empty = false;
  runStatus: RunStatus = 'AWAITING_REVIEW';
  runRequests = 0;
  decisions: unknown[] = [];

  fetch = async (url: string, init?: RequestInit) => {
    if (this.offline) throw new TypeError('offline');
    const path = new URL(url).pathname;
    const body: unknown = init?.body ? JSON.parse(String(init.body)) : null;
    if (path === '/api/cases' && body) {
      const detail = [{ loc: ['body', 'profile'], msg: 'Field required' }];
      return Response.json({ detail }, { status: 422 });
    }
    return Response.json(this.answer(path, body));
  };

  private answer(path: string, body: unknown): unknown {
    const summary = {
      id: 'CASE-007',
      full_name: 'Marcus Fennimore',
      customer_type: 'INDIVIDUAL',
      status: 'NEW',
      latest_run_id: null,
      latest_run_status: null,
    };
    switch (path) {
      case '/api/cases':
        return this.empty ? [] : [summary];
      case '/api/cases/CASE-007':
        return { ...summary, case_data: sampleCase };
      case '/api/cases/CASE-007/runs':
        return { run_id: 'run-1' };
      case '/api/runs/run-1/decision':
        this.decisions.push(body);
        this.runStatus = 'COMPLETED';
        return { run_id: 'run-1' };
      default:
        this.runRequests += 1;
        return this.run();
    }
  }

  private run() {
    const done = this.runStatus === 'COMPLETED';
    const created_at = '2026-01-01T10:00:00Z';
    return {
      id: 'run-1',
      status: this.runStatus,
      error: null,
      gate: { needs_human: true, reasons: ['Recommendation is REJECT'] },
      agent_results: [
        {
          id: 1,
          agent: 'recommendation',
          status: 'SUCCESS',
          attempts: 1,
          confidence: 0.95,
          findings: [],
          error: null,
          output: {
            decision: 'REJECT',
            reasons: ['Sanctions hit'],
            summary: 'Rejection is recommended.',
          },
        },
      ],
      human_decision: done
        ? { decision: 'REJECT', reviewer: 'Asha', comment: '' }
        : null,
      action: done ? { action: 'REJECTED', decided_by: 'HUMAN' } : null,
      audit_trail: [1, 2].map((id) => ({
        id,
        event_type: 'AGENT_FINISHED',
        actor: 'identity',
        details: { status: 'SUCCESS', attempts: id, duration_ms: 5 },
        created_at,
      })),
    };
  }
}

let server: FakeServer;

beforeEach(() => {
  server = new FakeServer();
  vi.stubGlobal('fetch', server.fetch);
  // The test DOM does not implement modal dialogs fully.
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
  };
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** Fake only the timers used for polling, so Vitest can still time its hooks. */
const useFakePolling = () =>
  vi.useFakeTimers({
    shouldAdvanceTime: true,
    toFake: ['setTimeout', 'clearTimeout'],
  });

const click = (name: string | RegExp) =>
  fireEvent.click(screen.getByRole('button', { name }));

async function openCaseAndRun() {
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: /Marcus/ }));
  fireEvent.click(await screen.findByRole('button', { name: 'Run review' }));
}

test('shows an error and recovers after a retry', async () => {
  server.offline = true;
  render(<App />);
  expect((await screen.findByRole('alert')).textContent).toContain(
    'Cannot reach the server',
  );
  server.offline = false;
  click('Try again');
  await screen.findByRole('button', { name: /Marcus/ });
  expect(screen.queryByRole('alert')).toBeNull();
});

test('shows an empty state', async () => {
  server.empty = true;
  render(<App />);
  await screen.findByText(/There are no cases yet/);
});

test('polls while running and stops when a human is needed', async () => {
  useFakePolling();
  const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
  server.runStatus = 'RUNNING';
  await openCaseAndRun();
  await waitFor(() => expect(server.runRequests).toBe(1));
  await wait(1000);
  await wait(1000);
  expect(server.runRequests).toBeGreaterThanOrEqual(3);
  expect(screen.queryByText('Reviewer name')).toBeNull();

  server.runStatus = 'AWAITING_REVIEW';
  await wait(1000);
  await screen.findByLabelText('Reviewer name');
  const requests = server.runRequests;
  await wait(5000);
  expect(server.runRequests).toBe(requests);
});

test('stops polling when the screen is closed', async () => {
  useFakePolling();
  server.runStatus = 'RUNNING';
  await openCaseAndRun();
  await waitFor(() => expect(server.runRequests).toBe(1));
  cleanup();
  await vi.advanceTimersByTimeAsync(5000);
  expect(server.runRequests).toBe(1);
});

test('needs a name, and a comment only when disagreeing', async () => {
  await openCaseAndRun();
  const reviewer = await screen.findByLabelText('Reviewer name');

  click('Approve');
  await screen.findByText('Enter your name');
  screen.getByText(/Explain why your decision differs/);
  expect(server.decisions).toEqual([]);

  fireEvent.change(reviewer, { target: { value: ' Asha ' } });
  click('Reject');
  await screen.findByText('Decided by Asha');
  expect(server.decisions).toEqual([
    { decision: 'REJECT', reviewer: 'Asha', comment: '' },
  ]);
  expect(screen.queryByLabelText('Reviewer name')).toBeNull();
});

test('labels the recheck and the agents that did not run', async () => {
  await openCaseAndRun();
  await screen.findByText('Identity recheck');
  screen.getByText('Succeeded, 1 attempt, 5 ms');
  screen.getByText('Succeeded, 2 attempts, 5 ms');
  expect(screen.getAllByText('Not run')).toHaveLength(3);
});

test('explains what is wrong with a new case', async () => {
  render(<App />);
  click('Add case');
  const field = screen.getByLabelText('Case JSON');

  fireEvent.change(field, { target: { value: '{' } });
  click('Save case');
  await screen.findByText(/This is not valid JSON/);

  fireEvent.change(field, { target: { value: '{"case_id": "X"}' } });
  click('Save case');
  await screen.findByText('profile: Field required');
});
