import { CASE_STATUS, RUN_STATUS, words } from '../labels';
import type { CaseSummary } from '../types';
import { ErrorMessage, Loading, Tag } from './common';

interface Props {
  cases: CaseSummary[] | null;
  error: string | null;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onRetry: () => void;
}

/** An active run matters more to a reviewer than the stored case status. */
function StatusTag({ item }: { item: CaseSummary }) {
  const run = item.latest_run_status;
  const label =
    run === 'AWAITING_REVIEW' || run === 'RUNNING'
      ? RUN_STATUS[run]
      : CASE_STATUS[item.status];
  return <Tag tone={label.tone}>{label.text}</Tag>;
}

export function CaseList({
  cases,
  error,
  selectedId,
  onSelect,
  onRetry,
}: Props) {
  return (
    <>
      {error && <ErrorMessage text={error} onRetry={onRetry} />}
      {!cases && !error && <Loading />}
      {cases?.length === 0 && (
        <p className="empty">
          There are no cases yet. Use “Add case” to create one.
        </p>
      )}
      <ul className="case-list">
        {cases?.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              aria-current={item.id === selectedId}
              onClick={() => onSelect(item.id)}
            >
              <span>
                <strong>{item.full_name}</strong>
                <small>
                  {item.id}, {words(item.customer_type).toLowerCase()}
                </small>
              </span>
              <StatusTag item={item} />
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}
