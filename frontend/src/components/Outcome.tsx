import { CASE_STATUS, RECOMMENDATION_TONE } from '../labels';
import type { DecisionRequest, Run } from '../types';
import { Bullets, ErrorMessage, Tag } from './common';
import { DecisionForm } from './DecisionForm';

interface Props {
  run: Run;
  onDecide: (decision: DecisionRequest) => Promise<string | null>;
}

export function Outcome({ run, onDecide }: Props) {
  const { gate, action, human_decision: human } = run;
  const result = run.agent_results.findLast(
    (r) => r.agent === 'recommendation',
  );
  const recommendation = result?.output;
  return (
    <>
      {recommendation && (
        <section>
          <div className="title-row">
            <h3>AI recommendation</h3>
            <Tag tone={RECOMMENDATION_TONE[recommendation.decision]}>
              {recommendation.decision}
            </Tag>
          </div>
          <p>{recommendation.summary}</p>
          <Bullets items={recommendation.reasons} />
        </section>
      )}
      {gate && (
        <section>
          <h3>Policy gate</h3>
          <p>
            {gate.needs_human
              ? 'A human must decide, because:'
              : 'Every condition for automatic approval was met.'}
          </p>
          <Bullets items={gate.reasons} />
        </section>
      )}
      {run.status === 'AWAITING_REVIEW' && (
        <DecisionForm
          key={run.id}
          recommendation={recommendation?.decision ?? null}
          onSubmit={onDecide}
        />
      )}
      {action && (
        <section>
          <div className="title-row">
            <h3>Final outcome</h3>
            <Tag tone={CASE_STATUS[action.action].tone}>
              {CASE_STATUS[action.action].text}
            </Tag>
          </div>
          <p>
            {action.decided_by === 'HUMAN' && human
              ? `Decided by ${human.reviewer}`
              : 'Decided automatically by policy'}
          </p>
          {human?.comment && <p>Comment: {human.comment}</p>}
        </section>
      )}
      {run.status === 'FAILED' && (
        <ErrorMessage text={`The run failed. ${run.error ?? 'Unknown error'}`} />
      )}
    </>
  );
}
