import { CASE_STATUS, RUN_MODE, words } from '../labels';
import type { CaseDetail, CaseDocument, RunMode } from '../types';
import { Tag } from './common';

interface Props {
  detail: CaseDetail;
  mode: RunMode;
  onModeChange: (mode: RunMode) => void;
  busy: boolean;
  awaitingReview: boolean;
  onRun: () => void;
}

const MODES = Object.keys(RUN_MODE) as RunMode[];

function describeDocument({ type, provided, expiry_date }: CaseDocument) {
  if (!provided) return `${words(type)}: missing`;
  return `${words(type)}: ${expiry_date ? `expires ${expiry_date}` : 'provided'}`;
}

function listFacts({ case_data: data }: CaseDetail): [string, string][] {
  const { profile, identity, address, employment } = data;
  const risks = Object.keys(data.risk_indicators).filter(
    (name) => data.risk_indicators[name],
  );
  const facts: [string, string][] = [
    ['Date of birth', profile.date_of_birth],
    ['Nationality', profile.nationality],
    [
      `Name on ${words(identity.document_type).toLowerCase()}`,
      identity.name_on_document,
    ],
    ['Date of birth on document', identity.dob_on_document],
    ['Document expiry', identity.expiry_date],
    [
      'Address',
      [address.line1, address.city, address.postal_code, address.country].join(
        ', ',
      ),
    ],
    ['Address on proof', address.address_on_proof ?? 'Not provided'],
    [
      'Employment',
      [
        words(employment.status),
        employment.employer_or_company,
        employment.industry,
      ]
        .filter(Boolean)
        .join(', '),
    ],
    ['Documents', data.documents.map(describeDocument).join('\n')],
    ['Risk indicators', risks.map(words).join(', ') || 'None'],
  ];
  if (data.simulate_failure) {
    facts.push(['Simulated failure (demo)', `${words(data.simulate_failure)} agent`]);
  }
  return facts;
}

export function CaseHeader(props: Props) {
  const { detail, mode, busy, awaitingReview } = props;
  const status = CASE_STATUS[detail.status];
  return (
    <section>
      <div className="title-row">
        <h2>{detail.case_data.profile.full_name}</h2>
        <Tag tone={status.tone}>{status.text}</Tag>
        <span className="muted">
          {detail.id}, {detail.case_data.customer_type.toLowerCase()}
        </span>
      </div>
      <dl className="facts">
        {listFacts(detail).map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="run-row">
        <fieldset className="modes" disabled={busy || awaitingReview}>
          <legend className="visually-hidden">Review mode</legend>
          {MODES.map((option) => (
            <label key={option}>
              <input
                type="radio"
                name="mode"
                checked={mode === option}
                onChange={() => props.onModeChange(option)}
              />
              <span>{RUN_MODE[option]}</span>
            </label>
          ))}
        </fieldset>
        <button
          type="button"
          className="primary"
          disabled={busy || awaitingReview}
          onClick={props.onRun}
        >
          {busy ? 'Running…' : 'Run review'}
        </button>
        {awaitingReview && (
          <span className="muted">
            Decide on the current review before starting another.
          </span>
        )}
      </div>
    </section>
  );
}
