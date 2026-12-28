import { useEffect, useState } from 'react';
import { decideRun, errorMessage, getCase, getRun, startRun } from '../api';
import type { CaseDetail, DecisionRequest, Run, RunMode } from '../types';
import { CaseHeader } from './CaseHeader';
import { ErrorMessage, Loading } from './common';
import { Findings } from './Findings';
import { Outcome } from './Outcome';
import { Timeline } from './Timeline';

const POLL_INTERVAL_MS = 1000;

interface Props {
  caseId: string;
  mode: RunMode;
  onModeChange: (mode: RunMode) => void;
  onRunFinished: () => Promise<void>;
}

export function CaseView({ caseId, mode, onModeChange, onRunFinished }: Props) {
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [loadCount, setLoadCount] = useState(0);

  const [runId, setRunId] = useState<string | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  // Changing this number starts polling the same run again.
  const [pollCount, setPollCount] = useState(0);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const loaded = await getCase(caseId);
        if (!active) return;
        setDetail(loaded);
        setDetailError(null);
        setRunId(loaded.latest_run_id);
      } catch (failure) {
        if (active) setDetailError(errorMessage(failure));
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [caseId, loadCount]);

  // Poll the run every second until it finishes or pauses for a human.
  useEffect(() => {
    if (!runId) return;
    const id = runId;
    let active = true;
    let timer: number | undefined;
    async function poll() {
      try {
        const latest = await getRun(id);
        if (!active) return;
        setRun(latest);
        setRunError(null);
        if (latest.status !== 'RUNNING') {
          const [loaded] = await Promise.all([getCase(caseId), onRunFinished()]);
          if (active) setDetail(loaded);
          return;
        }
      } catch (failure) {
        if (!active) return;
        // Keep polling, so the screen recovers when the server comes back.
        setRunError(`${errorMessage(failure)}. Retrying…`);
      }
      timer = window.setTimeout(() => void poll(), POLL_INTERVAL_MS);
    }
    void poll();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [caseId, runId, pollCount, onRunFinished]);

  async function handleStart() {
    setStarting(true);
    setRunError(null);
    try {
      const started = await startRun(caseId, mode);
      setRun(null);
      setRunId(started.run_id);
    } catch (failure) {
      setRunError(errorMessage(failure));
    } finally {
      setStarting(false);
    }
  }

  /** Return an error message, or null when the decision was accepted. */
  async function handleDecide(decision: DecisionRequest) {
    if (!runId) return 'No run is selected';
    try {
      await decideRun(runId, decision);
      return null;
    } catch (failure) {
      return errorMessage(failure);
    } finally {
      // Also after an error: someone else may have decided already.
      setPollCount((count) => count + 1);
    }
  }

  if (!detail) {
    return detailError ? (
      <ErrorMessage
        text={detailError}
        onRetry={() => setLoadCount((count) => count + 1)}
      />
    ) : (
      <Loading />
    );
  }

  const busy =
    starting || (runId !== null && !run) || run?.status === 'RUNNING';
  return (
    <>
      <CaseHeader
        detail={detail}
        mode={mode}
        onModeChange={onModeChange}
        busy={busy}
        awaitingReview={run?.status === 'AWAITING_REVIEW'}
        onRun={() => void handleStart()}
      />
      {runError && <ErrorMessage text={runError} />}
      {run && (
        <>
          <Timeline run={run} />
          <Findings run={run} />
          <Outcome run={run} onDecide={handleDecide} />
        </>
      )}
      {!run && busy && <Loading />}
      {!run && !busy && (
        <p className="empty">This case has not been reviewed yet.</p>
      )}
    </>
  );
}
