
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from src.agent.state import TalentScoutState
from src.agent.nodes import clarify_request_node


def test_interrupt_and_resume():

    # Build a small test graph using the actual clarification node.
    test_workflow = StateGraph(TalentScoutState)

    test_workflow.add_node(
        "clarify_request",
        clarify_request_node,
    )

    test_workflow.add_edge(
        START,
        "clarify_request",
    )

    test_workflow.add_edge(
        "clarify_request",
        END,
    )

    # Enable checkpointing.
    checkpointer = InMemorySaver()

    test_graph = test_workflow.compile(
        checkpointer=checkpointer,
    )

    # Use the same thread ID for pausing and resuming.
    config = {
        "configurable": {
            "thread_id": "clarification-test-001"
        }
    }

    # Initial hiring request.
    initial_state = {
        "hiring_request": {
            "role": "Engineer",
            "location": "Texas",
            "seniority": None,
            "work_mode": None,
            "currency": "USD",
        },
        "clarification_questions": [
            "Which engineering specialization are you hiring for?",
            "What seniority level do you need?",
            "Is the role remote, hybrid, or onsite?",
        ],
        "clarification_answers": [],
        "clarification_completed": False,
        "status": "awaiting_clarification",
        "errors": [],
    }

    # -------------------------------------------------
    # 1. Invoke the graph and expect an interruption.
    # -------------------------------------------------

    paused_result = test_graph.invoke(
        initial_state,
        config=config,
    )

    assert "__interrupt__" in paused_result, (
        "The graph did not pause for clarification."
    )

    print("PASS: Graph paused for human clarification.")

    print("\nQuestions presented to the user:")

    for item in paused_result["__interrupt__"]:
        for question in item.value.get("questions", []):
            print("-", question)

    # -------------------------------------------------
    # 2. Resume using the SAME thread ID.
    # -------------------------------------------------

    answers = {
        "role": "Software Engineer",
        "location": "Austin, Texas",
        "seniority": "Mid-level",
        "work_mode": "Hybrid",
        "currency": "USD",
    }

    resumed_result = test_graph.invoke(
        Command(resume=answers),
        config=config,
    )

    # -------------------------------------------------
    # 3. Verify the resumed state.
    # -------------------------------------------------

    assert resumed_result["clarification_completed"] is True

    assert (
        resumed_result["hiring_request"]["role"]
        == "Software Engineer"
    )

    assert (
        resumed_result["hiring_request"]["location"]
        == "Austin, Texas"
    )

    assert (
        resumed_result["hiring_request"]["seniority"]
        == "Mid-level"
    )

    assert (
        resumed_result["hiring_request"]["work_mode"]
        == "Hybrid"
    )

    print("\nPASS: Graph resumed successfully.")
    print("PASS: Original hiring request was updated.")
    print("PASS: Same thread ID was used.")

    print("\nUpdated hiring request:")

    print(resumed_result["hiring_request"])

    print("\nHuman-in-the-loop test completed successfully!")


if __name__ == "__main__":
    test_interrupt_and_resume()
