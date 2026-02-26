"""
LangGraph workflow builder for the appointment-assistance system.

The graph implements a middleware-style pipeline:

    intake ──> safety_check ──> validate ──> process ──> draft_response ──> human_review ──> finalize
                    |               |
                    v               v
               escalation       need_info

Middleware concepts implemented as graph nodes:
  - Safety Check     (moderation middleware)
  - Validation       (context-editing middleware)
  - Human Review     (HITL middleware)
  - PII Masking      (applied inside the trace logger)
"""

from langgraph.graph import StateGraph, END

from app.state import AppointmentState
from app.nodes import (
    intake_node,
    safety_node,
    validate_node,
    process_node,
    draft_response_node,
    human_review_node,
    finalize_node,
    escalation_node,
    need_info_node,
    route_after_safety,
    route_after_validate,
)


def build_graph():
    """Construct and compile the appointment-assistance StateGraph."""

    graph = StateGraph(AppointmentState)

    # --- register nodes ---
    graph.add_node("intake", intake_node)
    graph.add_node("safety_check", safety_node)
    graph.add_node("validate", validate_node)
    graph.add_node("process", process_node)
    graph.add_node("draft_response", draft_response_node)
    graph.add_node("human_review", human_review_node)
    graph.add_node("finalize", finalize_node)
    graph.add_node("escalation", escalation_node)
    graph.add_node("need_info", need_info_node)

    # --- entry point ---
    graph.set_entry_point("intake")

    # --- edges ---
    graph.add_edge("intake", "safety_check")

    # After safety: emergency → escalation, else → validate
    graph.add_conditional_edges(
        "safety_check",
        route_after_safety,
        {"escalation": "escalation", "validate": "validate"},
    )

    # After validate: missing info → need_info, else → process
    graph.add_conditional_edges(
        "validate",
        route_after_validate,
        {"need_info": "need_info", "process": "process"},
    )

    # Normal path: process → draft → human review → finalize → END
    graph.add_edge("process", "draft_response")
    graph.add_edge("draft_response", "human_review")
    graph.add_edge("human_review", "finalize")
    graph.add_edge("finalize", END)

    # Terminal branches
    graph.add_edge("escalation", END)
    graph.add_edge("need_info", END)

    return graph.compile()
