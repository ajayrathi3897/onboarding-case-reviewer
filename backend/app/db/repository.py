"""All SQL used by the application."""

from pathlib import Path
from typing import Any

from psycopg.types.json import Jsonb

from app.contracts.models import (
    AgentResult,
    AuditEventType,
    CaseAction,
    DecidedBy,
    GateDecision,
    HumanDecision,
    OnboardingCase,
    Recommendation,
    RunMode,
    RunStatus,
)
from app.db.pool import DbPool

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# The UI needs the latest run to reopen a paused review after a page reload.
LATEST_RUN_JOIN = (
    "LEFT JOIN LATERAL (SELECT id, status FROM workflow_runs"
    " WHERE case_id = c.id ORDER BY created_at DESC LIMIT 1) r ON true"
)

Row = dict[str, Any]

INSERT_AUDIT_EVENT = (
    "INSERT INTO audit_events (run_id, event_type, actor, details)"
    " VALUES (%s, %s, %s, %s)"
)


class Repository:
    def __init__(self, pool: DbPool) -> None:
        self._pool = pool

    def _fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[Row]:
        with self._pool.connection() as conn:
            return conn.execute(query, params).fetchall()

    def _fetch_one(self, query: str, params: tuple[Any, ...] = ()) -> Row | None:
        with self._pool.connection() as conn:
            return conn.execute(query, params).fetchone()

    def _execute(self, query: str, params: tuple[Any, ...] = ()) -> int:
        """Run a statement and return the number of affected rows."""
        with self._pool.connection() as conn:
            return conn.execute(query, params).rowcount

    def apply_schema(self) -> None:
        with self._pool.connection() as conn, conn.transaction():
            # A multi-statement script cannot be a prepared statement.
            conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"), prepare=False)

    # --- Cases ---

    def has_cases(self) -> bool:
        return self._fetch_one("SELECT 1 AS found FROM cases LIMIT 1") is not None

    def create_case(self, case: OnboardingCase) -> bool:
        """Return False if a case with this id already exists."""
        inserted = self._execute(
            "INSERT INTO cases (id, case_data) VALUES (%s, %s)"
            " ON CONFLICT (id) DO NOTHING",
            (case.case_id, Jsonb(case.model_dump(mode="json"))),
        )
        return inserted == 1

    def list_cases(self) -> list[Row]:
        return self._fetch_all(
            "SELECT c.id, c.status, c.case_data->>'customer_type' AS customer_type,"
            " c.case_data->'profile'->>'full_name' AS full_name, c.created_at,"
            " r.id AS latest_run_id, r.status AS latest_run_status"
            f" FROM cases c {LATEST_RUN_JOIN} ORDER BY c.id"
        )

    def get_case(self, case_id: str) -> Row | None:
        return self._fetch_one(
            "SELECT c.id, c.case_data, c.status, c.created_at,"
            " r.id AS latest_run_id, r.status AS latest_run_status"
            f" FROM cases c {LATEST_RUN_JOIN} WHERE c.id = %s",
            (case_id,),
        )

    # --- Workflow runs ---

    def create_run(self, run_id: str, case_id: str, mode: RunMode) -> None:
        with self._pool.connection() as conn, conn.transaction():
            conn.execute(
                "INSERT INTO workflow_runs (id, case_id, mode) VALUES (%s, %s, %s)",
                (run_id, case_id, mode),
            )
            conn.execute(
                INSERT_AUDIT_EVENT,
                (
                    run_id,
                    "RUN_STARTED",
                    "system",
                    Jsonb({"case_id": case_id, "mode": mode}),
                ),
            )

    def get_run(self, run_id: str) -> Row | None:
        return self._fetch_one(
            "SELECT id, case_id, mode, status, recommendation, gate, error,"
            " created_at, updated_at FROM workflow_runs WHERE id = %s",
            (run_id,),
        )

    def set_run_status(
        self, run_id: str, status: RunStatus, error: str | None = None
    ) -> None:
        self._execute(
            "UPDATE workflow_runs SET status = %s, error = %s, updated_at = now()"
            " WHERE id = %s",
            (status, error, run_id),
        )

    def set_run_recommendation(
        self, run_id: str, recommendation: Recommendation
    ) -> None:
        self._execute(
            "UPDATE workflow_runs SET recommendation = %s, updated_at = now()"
            " WHERE id = %s",
            (recommendation, run_id),
        )

    def set_run_gate(self, run_id: str, gate: GateDecision) -> None:
        self._execute(
            "UPDATE workflow_runs SET gate = %s, updated_at = now() WHERE id = %s",
            (Jsonb(gate.model_dump(mode="json")), run_id),
        )

    def fail_interrupted_runs(self) -> int:
        """Mark runs left RUNNING by a previous process as FAILED."""
        return self._execute(
            "UPDATE workflow_runs SET status = 'FAILED',"
            " error = 'Server stopped while the run was in progress',"
            " updated_at = now() WHERE status = 'RUNNING'"
        )

    # --- Agent executions ---

    def add_agent_execution(
        self, run_id: str, agent_input: dict[str, Any], result: AgentResult
    ) -> None:
        data = result.model_dump(mode="json")
        output = data["output"]
        self._execute(
            "INSERT INTO agent_executions (run_id, agent, status, attempts,"
            " confidence, input, output, findings, error, duration_ms)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                run_id,
                result.agent,
                result.status,
                result.attempts,
                result.confidence,
                Jsonb(agent_input),
                None if output is None else Jsonb(output),
                Jsonb(data["findings"]),
                result.error,
                result.duration_ms,
            ),
        )

    def list_agent_executions(self, run_id: str) -> list[Row]:
        return self._fetch_all(
            "SELECT id, agent, status, attempts, confidence, output, findings,"
            " error, duration_ms, created_at FROM agent_executions"
            " WHERE run_id = %s ORDER BY id",
            (run_id,),
        )

    # --- Human decisions ---

    def submit_human_decision(self, run_id: str, decision: HumanDecision) -> bool:
        """Claim a paused run and record its decision in one transaction.

        Only one caller can win the claim. Returns False, and changes nothing,
        if the run is not waiting for a decision.
        """
        with self._pool.connection() as conn, conn.transaction():
            claimed = conn.execute(
                "UPDATE workflow_runs SET status = 'RUNNING', updated_at = now()"
                " WHERE id = %s AND status = 'AWAITING_REVIEW'",
                (run_id,),
            ).rowcount
            if claimed == 0:
                return False
            conn.execute(
                "INSERT INTO human_decisions (run_id, decision, reviewer, comment)"
                " VALUES (%s, %s, %s, %s)",
                (run_id, decision.decision, decision.reviewer, decision.comment),
            )
            conn.execute(
                INSERT_AUDIT_EVENT,
                (
                    run_id,
                    "HUMAN_DECIDED",
                    decision.reviewer,
                    Jsonb(
                        {"decision": decision.decision, "comment": decision.comment}
                    ),
                ),
            )
            return True

    def get_human_decision(self, run_id: str) -> Row | None:
        return self._fetch_one(
            "SELECT decision, reviewer, comment, created_at FROM human_decisions"
            " WHERE run_id = %s ORDER BY id DESC LIMIT 1",
            (run_id,),
        )

    # --- Case actions ---

    def record_action(
        self, run_id: str, case_id: str, action: CaseAction, decided_by: DecidedBy
    ) -> bool:
        """Record the action and update the case status in one transaction.

        Only app/actions/execute.py may call this. Returns False, and changes
        nothing, if this run has already acted.
        """
        with self._pool.connection() as conn, conn.transaction():
            inserted = conn.execute(
                "INSERT INTO case_actions (run_id, case_id, action, decided_by)"
                " VALUES (%s, %s, %s, %s) ON CONFLICT (run_id) DO NOTHING",
                (run_id, case_id, action, decided_by),
            ).rowcount
            if inserted == 0:
                return False
            conn.execute(
                "UPDATE cases SET status = %s WHERE id = %s", (action, case_id)
            )
            return True

    def get_action(self, run_id: str) -> Row | None:
        return self._fetch_one(
            "SELECT action, decided_by, created_at FROM case_actions"
            " WHERE run_id = %s",
            (run_id,),
        )

    # --- Audit events (append-only) ---

    def add_audit_event(
        self,
        run_id: str,
        event_type: AuditEventType,
        actor: str,
        details: dict[str, Any],
    ) -> None:
        self._execute(INSERT_AUDIT_EVENT, (run_id, event_type, actor, Jsonb(details)))

    def list_audit_events(self, run_id: str) -> list[Row]:
        return self._fetch_all(
            "SELECT id, event_type, actor, details, created_at FROM audit_events"
            " WHERE run_id = %s ORDER BY id",
            (run_id,),
        )
