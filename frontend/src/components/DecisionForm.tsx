import { useState } from 'react';
import { DECISION } from '../labels';
import type {
  DecisionRequest,
  Recommendation,
  ReviewerDecision,
} from '../types';
import { ErrorMessage } from './common';

interface Props {
  recommendation: Recommendation | null;
  onSubmit: (decision: DecisionRequest) => Promise<string | null>;
}

const BUTTONS: [ReviewerDecision, string | undefined][] = [
  ['APPROVE', 'primary'],
  ['REJECT', 'danger'],
  ['REQUEST_INFO', undefined],
];

export function DecisionForm({ recommendation, onSubmit }: Props) {
  const [reviewer, setReviewer] = useState('');
  const [comment, setComment] = useState('');
  const [reviewerError, setReviewerError] = useState('');
  const [commentError, setCommentError] = useState('');
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  async function submit(decision: ReviewerDecision) {
    const name = reviewer.trim();
    const text = comment.trim();
    const needsComment = decision !== recommendation && !text;
    setSubmitError(null);
    setReviewerError(name ? '' : 'Enter your name');
    setCommentError(
      needsComment
        ? 'Explain why your decision differs from the recommendation'
        : '',
    );
    if (!name || needsComment) return;

    setSending(true);
    const error = await onSubmit({ decision, reviewer: name, comment: text });
    // On success the form stays disabled until the run moves on.
    if (error) {
      setSending(false);
      setSubmitError(error);
    }
  }

  return (
    <section>
      <h3>Your decision</h3>
      <fieldset className="decision" disabled={sending}>
        <legend className="visually-hidden">Your decision</legend>
        <label htmlFor="reviewer">Reviewer name</label>
        <input
          id="reviewer"
          value={reviewer}
          onChange={(event) => setReviewer(event.target.value)}
          aria-invalid={reviewerError !== ''}
          aria-describedby="reviewer-hint"
        />
        <p id="reviewer-hint" className="hint invalid">
          {reviewerError}
        </p>
        <label htmlFor="comment">Comment</label>
        <textarea
          id="comment"
          rows={3}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          aria-invalid={commentError !== ''}
          aria-describedby="comment-hint"
        />
        <p
          id="comment-hint"
          className={commentError ? 'hint invalid' : 'hint'}
        >
          {commentError ||
            'Required when your decision differs from the recommendation'}
        </p>
        {submitError && <ErrorMessage text={submitError} />}
        <div className="buttons">
          {BUTTONS.map(([decision, className]) => (
            <button
              key={decision}
              type="button"
              className={className}
              onClick={() => void submit(decision)}
            >
              {DECISION[decision]}
            </button>
          ))}
        </div>
      </fieldset>
    </section>
  );
}
