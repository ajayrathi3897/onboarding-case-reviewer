import {
  AGENT,
  CASE_STATUS,
  DECISION,
  RUN_MODE,
  RUN_STATUS,
} from '../labels';
import type { AgentName, AuditEvent, Run } from '../types';
import { Tag } from './common';

function describe(event: AuditEvent, isRecheck: boolean): [string, string] {
  switch (event.event_type) {
    case 'RUN_STARTED':
      return ['Run started', RUN_MODE[event.details.mode]];
    case 'AGENT_FINISHED': {
      const { status, attempts, duration_ms } = event.details;
      return [
        `${AGENT[event.actor as AgentName]}${isRecheck ? ' recheck' : ''}`,
        `${status === 'SUCCESS' ? 'Succeeded' : 'Failed'}, ` +
          `${attempts} attempt${attempts === 1 ? '' : 's'}, ${duration_ms} ms`,
      ];
    }
    case 'SUPERVISOR_ROUTED':
      return [
        `Supervisor: ${event.details.reason}`,
        `Next: ${event.details.next.replaceAll('_', ' ')}`,
      ];
    case 'GATE_DECIDED':
      return [
        'Policy gate',
        event.details.needs_human ? 'Needs a human' : 'Passed automatically',
      ];
    case 'HUMAN_DECIDED':
      return [
        `Human decision by ${event.actor}`,
        DECISION[event.details.decision],
      ];
    case 'ACTION_EXECUTED':
      return ['Action executed', CASE_STATUS[event.details.action].text];
  }
}

export function Timeline({ run }: { run: Run }) {
  const status = RUN_STATUS[run.status];
  const firstIdentity = run.audit_trail.find(
    (event) =>
      event.event_type === 'AGENT_FINISHED' && event.actor === 'identity',
  );
  return (
    <section>
      <div className="title-row">
        <h3>Execution timeline</h3>
        <Tag tone={status.tone}>{status.text}</Tag>
      </div>
      <ol className="timeline" aria-busy={run.status === 'RUNNING'}>
        {run.audit_trail.map((event) => {
          const isRecheck =
            event.actor === 'identity' && event.id !== firstIdentity?.id;
          const [title, details] = describe(event, isRecheck);
          const failed =
            event.event_type === 'AGENT_FINISHED' &&
            event.details.status === 'FAILED';
          return (
            <li key={event.id} className={failed ? 'failed' : undefined}>
              <span>{title}</span>
              <span className="details">{details}</span>
              <time dateTime={event.created_at}>
                {new Date(event.created_at).toLocaleTimeString()}
              </time>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
