"""The workflow graph: supervisor routing, human review and wiring."""

from typing import Any, Callable, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.graph.state import CaseState

Route = Literal["identity_recheck", "risk_agent", "recommendation_agent"]


def supervisor(state: CaseState) -> Command[Route]:
    r = state["results"]
    rechecks = state.get("recheck_count", 0)

    def go(target: Route, reason: str, **update: Any) -> Command[Route]:
        event = {"node": "supervisor", "next": target, "reason": reason}
        return Command(goto=target, update={"trace": [event], **update})

    if any(x["status"] == "FAILED" for x in r.values()):
        return go("recommendation_agent", "An agent failed")
    if r["completeness"]["output"]["critical_missing"]:
        return go("recommendation_agent", "Critical document missing")
    if r["identity"]["confidence"] < 0.6 and rechecks < 1:
        return go("identity_recheck", "Low identity confidence",
                  recheck_count=rechecks + 1)
    if "risk" not in r:
        return go("risk_agent", "Risk not assessed yet")
    return go("recommendation_agent", "All findings ready")


def human_review(state: CaseState) -> dict[str, Any]:
    # This node restarts from its first line on resume:
    # keep all side effects after interrupt().
    decision = interrupt({"gate": state["gate"]})
    return {"human_decision": decision}


def after_gate(state: CaseState) -> Literal["human_review", "execute_action"]:
    return "human_review" if state["gate"]["needs_human"] else "execute_action"


def build_graph(nodes: dict[str, Callable[..., Any]], checkpointer: Any) -> Any:
    g = StateGraph(CaseState)
    for name in ("intake", "completeness_agent", "identity_agent",
                 "identity_recheck", "risk_agent", "recommendation_agent",
                 "policy_gate", "execute_action"):
        g.add_node(name, nodes[name])
    g.add_node("supervisor", supervisor)
    g.add_node("human_review", human_review)

    g.add_edge(START, "intake")
    g.add_edge("intake", "completeness_agent")
    g.add_edge("intake", "identity_agent")
    g.add_edge(["completeness_agent", "identity_agent"], "supervisor")
    g.add_edge("identity_recheck", "supervisor")
    g.add_edge("risk_agent", "supervisor")
    g.add_edge("recommendation_agent", "policy_gate")
    g.add_conditional_edges("policy_gate", after_gate)
    g.add_edge("human_review", "execute_action")
    g.add_edge("execute_action", END)
    return g.compile(checkpointer=checkpointer)
