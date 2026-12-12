
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from src.agent.state import TalentScoutState

from src.agent.nodes import (
    assess_request_node,
    clarify_request_node,
    create_search_plan_node,
    safe_fetch_jobs_node,
    check_postings_node,
    broaden_search_plan_node,
    analyze_market_node,
    build_report_node,
)

from src.config import TARGET_POSTINGS


# =========================================================
# 1. ROUTING FUNCTIONS
# =========================================================

def route_after_assessment(state: TalentScoutState):
    """Decide whether clarification is necessary."""

    if state.get("is_request_clear", False):
        return "create_search_plan"

    return "clarify_request"


def route_after_search(state):
    """
    Decide whether to analyze the collected postings
    or broaden the search to collect more evidence.
    """

    count = state.get("unique_postings_count", 0)

    retry_limit_reached = state.get(
        "search_limit_reached",
        False,
    )

    # Preferred target reached.
    if count >= TARGET_POSTINGS:
        return "analyze_market"

    # Do not retry indefinitely.
    if retry_limit_reached:
        return "analyze_market"

    # Collect more postings.
    return "broaden_search_plan"


# =========================================================
# 2. BUILD THE LANGGRAPH WORKFLOW
# =========================================================

def build_graph():
    """Create and compile the Talent Market Scout workflow."""

    workflow = StateGraph(TalentScoutState)

    # -----------------------------------------------------
    # Register nodes
    # -----------------------------------------------------

    workflow.add_node(
        "assess_request",
        assess_request_node,
    )

    workflow.add_node(
        "clarify_request",
        clarify_request_node,
    )

    workflow.add_node(
        "create_search_plan",
        create_search_plan_node,
    )

    workflow.add_node(
        "fetch_jobs",
        safe_fetch_jobs_node,
    )

    workflow.add_node(
        "check_postings",
        check_postings_node,
    )

    workflow.add_node(
        "broaden_search_plan",
        broaden_search_plan_node,
    )

    workflow.add_node(
        "analyze_market",
        analyze_market_node,
    )

    workflow.add_node(
        "build_report",
        build_report_node,
    )

    # -----------------------------------------------------
    # Initial workflow
    # -----------------------------------------------------

    workflow.add_edge(
        START,
        "assess_request",
    )

    # -----------------------------------------------------
    # Conditional clarification
    # -----------------------------------------------------

    workflow.add_conditional_edges(
        "assess_request",
        route_after_assessment,
        {
            "create_search_plan": "create_search_plan",
            "clarify_request": "clarify_request",
        },
    )

    # After the user answers, continue to planning.
    workflow.add_edge(
        "clarify_request",
        "create_search_plan",
    )

    # -----------------------------------------------------
    # Search workflow
    # -----------------------------------------------------

    workflow.add_edge(
        "create_search_plan",
        "fetch_jobs",
    )

    workflow.add_edge(
        "fetch_jobs",
        "check_postings",
    )

    workflow.add_conditional_edges(
        "check_postings",
        route_after_search,
        {
            "analyze_market": "analyze_market",
            "broaden_search_plan": "broaden_search_plan",
        },
    )

    # Retry after broadening the search plan.
    workflow.add_edge(
        "broaden_search_plan",
        "fetch_jobs",
    )

    # -----------------------------------------------------
    # Analysis and final report
    # -----------------------------------------------------

    workflow.add_edge(
        "analyze_market",
        "build_report",
    )

    workflow.add_edge(
        "build_report",
        END,
    )

    # -----------------------------------------------------
    # Compile with an in-memory checkpointer.
    # This enables interrupt/resume on the same thread.
    # -----------------------------------------------------

    checkpointer = InMemorySaver()

    compiled_graph = workflow.compile(
        checkpointer=checkpointer,
    )

    return compiled_graph


# Create the graph instance.
graph = build_graph()
