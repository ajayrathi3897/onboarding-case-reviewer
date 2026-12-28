import { AGENT, SEVERITY_TONE } from '../labels';
import type { AgentName, AgentResult, Run } from '../types';
import { Tag } from './common';

const AGENTS = Object.keys(AGENT) as AgentName[];

function AgentSummary(props: { result?: AgentResult; running: boolean }) {
  const { result, running } = props;
  if (!result) return <span>{running ? 'Waiting' : 'Not run'}</span>;
  if (result.status === 'FAILED') return <Tag tone="bad">FAILED</Tag>;
  return <span>Confidence {Math.round(result.confidence * 100)}%</span>;
}

export function Findings({ run }: { run: Run }) {
  return (
    <section>
      <h3>Findings by agent</h3>
      <div className="cards">
        {AGENTS.map((agent) => {
          // The last result wins, because a recheck replaces the first one.
          const result = run.agent_results.findLast((r) => r.agent === agent);
          return (
            <article key={agent} className="card">
              <header>
                <h4>{AGENT[agent]}</h4>
                <AgentSummary
                  result={result}
                  running={run.status === 'RUNNING'}
                />
              </header>
              {result?.agent === 'risk' && result.output && (
                <p>
                  Score {result.output.score} of 100, {result.output.level} risk
                </p>
              )}
              {result?.status === 'FAILED' && (
                <p>
                  {result.error} (after {result.attempts} attempts)
                </p>
              )}
              {result?.status === 'SUCCESS' && result.findings.length === 0 && (
                <p className="muted">No findings</p>
              )}
              {result?.findings.map((finding) => (
                <div key={finding.code} className="finding">
                  <Tag tone={SEVERITY_TONE[finding.severity]}>
                    {finding.severity}
                  </Tag>
                  <div>
                    {finding.message}
                    <div className="muted">{finding.evidence}</div>
                  </div>
                </div>
              ))}
            </article>
          );
        })}
      </div>
    </section>
  );
}
