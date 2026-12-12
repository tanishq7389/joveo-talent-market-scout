
from unittest.mock import patch

from src.agent.nodes import build_report_node


def test_zero_postings_report():

    state = {
        "hiring_request": {
            "role": "Software Engineer",
            "location": "Austin, Texas, USA",
            "seniority": "Mid-level",
            "work_mode": "Hybrid",
            "currency": "USD",
        },
        "job_postings": [],
        "unique_postings_count": 0,
        "market_analysis": {
            "relevant_postings": 0,
            "recent_postings": 0,
            "recent_period_days": 30,
            "top_employers": [],
            "compensation": None,
            "most_requested_skills": [],
            "skill_combinations": [],
            "salary_disclosing_postings": 0,
            "salary_predicted_postings": 0,
            "salary_invalid_postings": 0,
            "salary_disclosure_percentage": 0.0,
        },
        "search_metadata": [],
        "errors": [],
        "search_retry_count": 2,
        "clarification_questions": [],
        "clarification_answers": [],
    }

    # Replace the entire LLM object with a mock.
    # If the zero-posting safeguard works, it will never be used.
    with patch("src.agent.nodes.llm") as mock_llm:

        result = build_report_node(state)

        mock_llm.with_structured_output.assert_not_called()

    brief = result["final_brief"]

    assert brief["hiring_outlook"] == "Insufficient Data"
    assert brief["market_metrics"]["relevant_postings"] == 0

    assert brief["market_metrics"]["top_employers"] == []
    assert brief["market_metrics"]["most_requested_skills"] == []
    assert brief["market_metrics"]["compensation"] is None

    assert brief["recommendations"]["salary_band"] is None
    assert brief["recommendations"]["top_skills_for_job_description"] == []

    assert result["status"] == "report_generated_insufficient_data"

    print("PASS: Zero-posting safeguard works.")
    print("PASS: Hiring outlook is Insufficient Data.")
    print("PASS: No invented skills, employers, or salary.")
    print("PASS: Gemini was not called.")
    print("PASS: Structured report generated successfully.")


if __name__ == "__main__":
    test_zero_postings_report()
