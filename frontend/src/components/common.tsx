import type { ReactNode } from 'react';
import type { Tone } from '../labels';

/** A small coloured label. The text always carries the meaning too. */
export function Tag({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`tag ${tone}`}>{children}</span>;
}

export function Loading() {
  return (
    <p className="empty" role="status">
      Loading…
    </p>
  );
}

export function ErrorMessage(props: { text: string; onRetry?: () => void }) {
  return (
    <div className="error" role="alert">
      <span>{props.text}</span>
      {props.onRetry && (
        <button type="button" onClick={props.onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Bullets({ items }: { items: string[] }) {
  if (items.length === 0) return null;
  return (
    <ul>
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}
