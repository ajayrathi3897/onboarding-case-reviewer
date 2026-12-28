-- Applied at every startup, so every statement must be safe to repeat.

CREATE TABLE IF NOT EXISTS cases (
    id          text PRIMARY KEY,
    case_data   jsonb NOT NULL,
    status      text NOT NULL DEFAULT 'NEW'
                CHECK (status IN ('NEW', 'APPROVED', 'REJECTED', 'INFO_REQUESTED')),
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workflow_runs (
    id              text PRIMARY KEY,
    case_id         text NOT NULL REFERENCES cases (id),
    mode            text NOT NULL
                    CHECK (mode IN ('HUMAN_APPROVAL', 'EXCEPTION_ONLY')),
    status          text NOT NULL DEFAULT 'RUNNING'
                    CHECK (status IN ('RUNNING', 'AWAITING_REVIEW', 'COMPLETED', 'FAILED')),
    recommendation  text CHECK (recommendation IN ('APPROVE', 'REJECT', 'REFER')),
    gate            jsonb,
    error           text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS workflow_runs_case_id_idx ON workflow_runs (case_id);

CREATE TABLE IF NOT EXISTS agent_executions (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id       text NOT NULL REFERENCES workflow_runs (id),
    agent        text NOT NULL
                 CHECK (agent IN ('completeness', 'identity', 'risk', 'recommendation')),
    status       text NOT NULL CHECK (status IN ('SUCCESS', 'FAILED')),
    attempts     integer NOT NULL,
    confidence   double precision NOT NULL,
    input        jsonb NOT NULL,
    output       jsonb,
    findings     jsonb NOT NULL,
    error        text,
    duration_ms  integer NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS agent_executions_run_id_idx ON agent_executions (run_id);

CREATE TABLE IF NOT EXISTS human_decisions (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id      text NOT NULL REFERENCES workflow_runs (id),
    decision    text NOT NULL
                CHECK (decision IN ('APPROVE', 'REJECT', 'REQUEST_INFO')),
    reviewer    text NOT NULL,
    comment     text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS human_decisions_run_id_idx ON human_decisions (run_id);

CREATE TABLE IF NOT EXISTS case_actions (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id      text NOT NULL UNIQUE REFERENCES workflow_runs (id),
    case_id     text NOT NULL REFERENCES cases (id),
    action      text NOT NULL
                CHECK (action IN ('APPROVED', 'REJECTED', 'INFO_REQUESTED')),
    decided_by  text NOT NULL CHECK (decided_by IN ('POLICY', 'HUMAN')),
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS case_actions_case_id_idx ON case_actions (case_id);

-- Append-only: the application only inserts and reads.
CREATE TABLE IF NOT EXISTS audit_events (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id      text NOT NULL REFERENCES workflow_runs (id),
    event_type  text NOT NULL,
    actor       text NOT NULL,
    details     jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_events_run_id_idx ON audit_events (run_id);
