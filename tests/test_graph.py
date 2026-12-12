
from src.agent.graph import graph


def test_graph_compiles():

    assert graph is not None

    nodes = graph.get_graph().nodes

    expected_nodes = [
        "assess_request",
        "clarify_request",
        "create_search_plan",
        "fetch_jobs",
        "check_postings",
        "broaden_search_plan",
        "analyze_market",
        "build_report",
    ]

    for node in expected_nodes:
        assert node in nodes, (
            f"Missing node in graph: {node}"
        )

    print("Graph compiled successfully!")

    print("\nRegistered workflow nodes:")

    for node in expected_nodes:
        print("-", node)

    print("\nAll expected nodes are present!")


if __name__ == "__main__":
    test_graph_compiles()
