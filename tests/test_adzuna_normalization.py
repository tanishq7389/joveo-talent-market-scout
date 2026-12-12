from src.api.adzuna import (
    detect_country,
    normalize_job,
    normalize_prediction_flag,
)


def test_country_detection():
    assert detect_country("Bangalore, India") == "in"
    assert detect_country("Austin, Texas, USA") == "us"
    assert detect_country("London, United Kingdom") == "gb"
    assert detect_country("Singapore") == "sg"


def test_salary_normalization():
    assert normalize_prediction_flag("0") is False
    assert normalize_prediction_flag("1") is True
    assert normalize_prediction_flag("unknown") is None

    job = normalize_job(
        {
            "id": 123,
            "title": "Analyst",
            "company": {"display_name": "Example Co"},
            "salary_min": 50000,
            "salary_max": 70000,
            "salary_is_predicted": "0",
        },
        country="us",
    )

    assert job["id"] == "123"
    assert job["salary_currency"] == "USD"
    assert job["salary_currency_source"] == "Country-based fallback"
    assert job["salary_is_predicted"] is False


if __name__ == "__main__":
    test_country_detection()
    test_salary_normalization()
    print("Adzuna country and salary normalization tests passed.")
