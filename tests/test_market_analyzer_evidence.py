
from src.analysis.market_analyzer import analyze_market


def test_combined_skill_counts():
    postings = [
        {
            "id": "1",
            "title": "Data Analyst",
            "description": "Strong SQL and Python skills required.",
            "company": "Company A",
        },
        {
            "id": "2",
            "title": "Data Analyst",
            "description": "SQL, Python and Excel required.",
            "company": "Company B",
        },
        {
            "id": "3",
            "title": "Data Analyst",
            "description": "SQL and Tableau required.",
            "company": "Company C",
        },
        {
            "id": "4",
            "title": "Data Analyst",
            "description": "Python and Excel required.",
            "company": "Company D",
        },
        {
            "id": "1",
            "title": "Data Analyst",
            "description": "SQL and Python.",
            "company": "Company A",
        },
    ]

    result = analyze_market(postings)

    assert result.relevant_postings == 4

    skill_counts = {
        item.skill: item.postings_count
        for item in result.most_requested_skills
    }

    assert skill_counts["sql"] == 3
    assert skill_counts["python"] == 3

    combinations = {
        tuple(item.skills): item.postings_count
        for item in result.skill_combinations
    }

    assert combinations[("python", "sql")] == 2

    print("PASS: Combined skill counts are calculated correctly.")


def test_salary_disclosure():
    postings = [
        {
            "id": "1",
            "title": "Analyst",
            "description": "SQL",
            "company": "A",
            "salary_min": 500000,
            "salary_max": 700000,
            "salary_currency": "INR",
            "salary_is_predicted": False,
        },
        {
            "id": "2",
            "title": "Analyst",
            "description": "Python",
            "company": "B",
            "salary_min": 600000,
            "salary_max": 800000,
            "salary_currency": "INR",
            "salary_is_predicted": True,
        },
        {
            "id": "3",
            "title": "Analyst",
            "description": "Excel",
            "company": "C",
        },
        {
            "id": "4",
            "title": "Analyst",
            "description": "Power BI",
            "company": "D",
            "salary_min": 400000,
            "salary_max": 500000,
            "salary_currency": None,
            "salary_is_predicted": False,
        },
    ]

    result = analyze_market(postings)

    assert result.salary_disclosing_postings == 2
    assert result.salary_predicted_postings == 1
    assert result.salary_invalid_postings == 1
    assert result.salary_disclosure_percentage == 50.0

    assert result.compensation is not None
    assert result.compensation.currency == "INR"
    assert result.compensation.postings_disclosing_salary == 1

    print("PASS: Salary disclosure is separated from usable compensation.")


if __name__ == "__main__":
    test_combined_skill_counts()
    test_salary_disclosure()
    print("\nAll evidence tests passed!")
