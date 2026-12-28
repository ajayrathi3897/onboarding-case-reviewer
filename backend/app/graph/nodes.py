"""Node functions: they connect the agents, gate and actions to the graph."""

from collections.abc import Callable
from typing import Any

from app.actions.execute import execute_action
from app.agents.base import Agent, run_agent
from app.agents.completeness import CompletenessAgent
from app.agents.identity import IdentityAgent
from app.agents.recommendation import RecommendationAgent, summarise
from app.agents.risk import RiskAgent
from app.config import Settings
from app.contracts.models import (
    AgentName,
    AgentResult,
    CompletenessInput,
    Contract,
    GateDecision,
    HumanDecision,
    IdentityInput,
    OnboardingCase,
    RecommendationInput,
    RecommendationOutput,
    RiskInput,
)
from app.db.repository import Repository
from app.graph.state import CaseState
from app.llm.provider import LLMProvider
from app.policy.gate import evaluate_gate

Node = Callable[[CaseState], dict[str, Any]]


def load_case(state: CaseState) -> OnboardingCase:
    return OnboardingCase.model_validate(state["case_data"])


def load_results(state: CaseState) -> dict[AgentName, AgentResult]:
    results = [AgentResult.model_validate(r) for r in state["results"].values()]
    return {result.agent: result for result in results}


def build_nodes(
    repository: Repository, llm: LLMProvider, settings: Settings
) -> dict[str, Node]:
    completeness_agent = CompletenessAgent(llm)
    identity_agent = IdentityAgent(llm)
    risk_agent = RiskAgent(llm)
    recommendation_agent = RecommendationAgent(llm)

    def execute_agent(
        state: CaseState, agent: Agent[Any, Any], agent_input: Contract
    ) -> AgentResult:
        result = run_agent(
            agent,
            agent_input,
            simulate_failure=state["case_data"]["simulate_failure"] == agent.name,
        )
        repository.add_agent_execution(
            state["run_id"], agent_input.model_dump(mode="json"), result
        )
        repository.add_audit_event(
            state["run_id"],
            "AGENT_FINISHED",
            agent.name,
            {
                "status": result.status,
                "attempts": result.attempts,
                "confidence": result.confidence,
                "duration_ms": result.duration_ms,
            },
        )
        return result

    def record_routing(state: CaseState) -> None:
        """Audit the supervisor decision that led to the current node."""
        event = state["trace"][-1]
        repository.add_audit_event(
            state["run_id"],
            "SUPERVISOR_ROUTED",
            event["node"],
            {"next": event["next"], "reason": event["reason"]},
        )

    def as_update(result: AgentResult) -> dict[str, Any]:
        return {"results": {result.agent: result.model_dump(mode="json")}}

    def intake(state: CaseState) -> dict[str, Any]:
        case = load_case(state)
        if not settings.allow_simulated_failures:
            case.simulate_failure = None
        return {"case_data": case.model_dump(mode="json")}

    def run_completeness(state: CaseState) -> dict[str, Any]:
        case = load_case(state)
        agent_input = CompletenessInput(
            customer_type=case.customer_type, documents=case.documents
        )
        return as_update(execute_agent(state, completeness_agent, agent_input))

    def run_identity(state: CaseState, recheck: bool) -> dict[str, Any]:
        case = load_case(state)
        agent_input = IdentityInput(
            profile=case.profile,
            identity=case.identity,
            address=case.address,
            recheck=recheck,
        )
        return as_update(execute_agent(state, identity_agent, agent_input))

    def check_identity(state: CaseState) -> dict[str, Any]:
        return run_identity(state, recheck=False)

    def recheck_identity(state: CaseState) -> dict[str, Any]:
        record_routing(state)
        return run_identity(state, recheck=True)

    def run_risk(state: CaseState) -> dict[str, Any]:
        record_routing(state)
        results = load_results(state)
        agent_input = RiskInput(
            case=load_case(state),
            completeness=results["completeness"],
            identity=results["identity"],
        )
        return as_update(execute_agent(state, risk_agent, agent_input))

    def run_recommendation(state: CaseState) -> dict[str, Any]:
        record_routing(state)
        agent_input = RecommendationInput(
            results=[summarise(result) for result in load_results(state).values()]
        )
        result = execute_agent(state, recommendation_agent, agent_input)
        if isinstance(result.output, RecommendationOutput):
            repository.set_run_recommendation(state["run_id"], result.output.decision)
        return as_update(result)

    def policy_gate(state: CaseState) -> dict[str, Any]:
        gate = evaluate_gate(
            mode=state["mode"],
            results=load_results(state),
            identity_expiry_date=load_case(state).identity.expiry_date,
            min_confidence=settings.auto_approve_min_confidence,
        )
        gate_data = gate.model_dump(mode="json")
        repository.set_run_gate(state["run_id"], gate)
        repository.add_audit_event(
            state["run_id"], "GATE_DECIDED", "policy_gate", gate_data
        )
        return {"gate": gate_data}

    def execute(state: CaseState) -> dict[str, Any]:
        human = state.get("human_decision")
        execute_action(
            repository,
            run_id=state["run_id"],
            case_id=state["case_data"]["case_id"],
            gate=GateDecision.model_validate(state["gate"]),
            human=HumanDecision.model_validate(human) if human else None,
        )
        return {}

    return {
        "intake": intake,
        "completeness_agent": run_completeness,
        "identity_agent": check_identity,
        "identity_recheck": recheck_identity,
        "risk_agent": run_risk,
        "recommendation_agent": run_recommendation,
        "policy_gate": policy_gate,
        "execute_action": execute,
    }
