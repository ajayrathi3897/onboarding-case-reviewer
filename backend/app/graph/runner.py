"""Starts and resumes workflow runs, and keeps the run status correct."""

import logging
import traceback
from typing import Any

from langgraph.types import Command

from app.agents.base import describe_error
from app.contracts.models import HumanDecision, OnboardingCase, RunMode
from app.db.repository import Repository

logger = logging.getLogger(__name__)


class Runner:
    def __init__(self, graph: Any, repository: Repository) -> None:
        self._graph = graph
        self._repository = repository

    def start(self, run_id: str, case: OnboardingCase, mode: RunMode) -> None:
        """Run a new workflow until it finishes or pauses for a human."""
        self._invoke(
            run_id,
            {"run_id": run_id, "case_data": case.model_dump(mode="json"), "mode": mode},
        )

    def resume(self, run_id: str, decision: HumanDecision) -> None:
        """Continue a paused workflow with the human decision."""
        self._invoke(run_id, Command(resume=decision.model_dump(mode="json")))

    def _invoke(self, run_id: str, graph_input: Any) -> None:
        config = {"configurable": {"thread_id": run_id}, "recursion_limit": 25}
        try:
            self._graph.invoke(graph_input, config)
            paused = bool(self._graph.get_state(config).next)
            self._repository.set_run_status(
                run_id, "AWAITING_REVIEW" if paused else "COMPLETED"
            )
        # Whatever goes wrong, the run must not stay on RUNNING.
        except Exception as exc:
            error = describe_error(exc)
            # Log the stack but not the message, which may hold personal data.
            stack = "".join(traceback.format_tb(exc.__traceback__))
            logger.error("Run %s failed: %s\n%s", run_id, error, stack)
            self._repository.set_run_status(run_id, "FAILED", error)
