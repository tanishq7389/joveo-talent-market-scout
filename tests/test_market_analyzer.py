
from src.analysis.market_analyzer import analyze_market


def test_market_analysis():
    """Test the analysis engine with controlled sample records."""

    sample_jobs = [
        {
            "id": "101",
            "title": "Data Analyst",
            "company": "Company A",
            "description": "Python, SQL, Excel and Power BI required.",
            "created": "2026-12-10T10:00:00Z",
            "salary_min": 500000,
            "salary_max": 800000,
            "salary_currency": "INR",
            "salary_is_predicted": False,
        },
        {
            "id": "102",
            "title": "Business Data Analyst",
            "company": "Company A",
            "description": "Python, SQL, Tableau and statistics.",
            "created": "2026-12-09T10:00:00Z",
            "salary_min": 600000,
            "salary_max": 900000,
            "salary_currency": "INR",
            "salary_is_predicted": False,
        },
        {
            "id": "103",
            "title": "Junior Analyst",
            "company": "Company B",
            "description": "Excel and SQL experience.",
            "created": "2026-11-01T10:00:00Z",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "salary_is_predicted": None,
        },
        # Duplicate ID: should not be counted twice.
        {
            "id": "101",
            "title": "Data Analyst",
            "company": "Company A",
            "description": "Python and SQL.",
            "created": "2026-12-10T10:00:00Z",
        },
    ]

    result = analyze_market(sample_jobs)

    assert result.relevant_postings == 3
    assert result.recent_postings == 2

    assert result.top_employers[0].employer == "Company A"
    assert result.top_employers[0].postings_count == 2

    skills = {
        item.skill: item.postings_count
        for item in result.most_requested_skills
    }

    assert skills["python"] == 2
    assert skills["sql"] == 3
    assert skills["excel"] == 2

    assert result.compensation is not None
    assert result.compensation.currency == "INR"
    assert result.compensation.postings_disclosing_salary == 2

    print("Market analysis test passed!")
    print("Unique postings:", result.relevant_postings)
    print("Recent postings:", result.recent_postings)
    print("Top employers:", [
        item.model_dump() for item in result.top_employers
    ])
    print("Top skills:", [
        item.model_dump() for item in result.most_requested_skills
    ])
    print("Compensation:", result.compensation.model_dump())


if __name__ == "__main__":
    test_market_analysis()
