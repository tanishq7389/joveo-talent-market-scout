
import re
import requests

from src.config import (
    ADZUNA_APP_ID,
    ADZUNA_APP_KEY,
    ADZUNA_COUNTRY,
)

BASE_URL = "https://api.adzuna.com/v1/api"


# Recognized US state names.
US_STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas",
    "California", "Colorado", "Connecticut", "Delaware",
    "Florida", "Georgia", "Hawaii", "Idaho",
    "Illinois", "Indiana", "Iowa", "Kansas",
    "Kentucky", "Louisiana", "Maine", "Maryland",
    "Massachusetts", "Michigan", "Minnesota", "Mississippi",
    "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma",
    "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas",
    "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming",
]


# Explicit country-name patterns.
COUNTRY_PATTERNS = {
    "in": [
        r"\bindia\b",
    ],
    "us": [
        r"\busa\b",
        r"\bu\.s\.a\.?\b",
        r"\bunited states\b",
        r"\bunited states of america\b",
        r"\bu\.s\.?\b",
    ],
    "gb": [
        r"\buk\b",
        r"\bu\.k\.?\b",
        r"\bunited kingdom\b",
        r"\bgreat britain\b",
        r"\bengland\b",
    ],
    "sg": [r"\bsingapore\b"],
    "au": [r"\baustralia\b"],
    "ca": [r"\bcanada\b"],
    "de": [r"\bgermany\b"],
    "fr": [r"\bfrance\b"],
    "nl": [r"\bnetherlands\b"],
    "za": [r"\bsouth africa\b"],
    "pl": [r"\bpoland\b"],
    "nz": [r"\bnew zealand\b"],
}


COUNTRY_CURRENCIES = {
    "in": "INR",
    "us": "USD",
    "gb": "GBP",
    "sg": "SGD",
    "au": "AUD",
    "ca": "CAD",
    "de": "EUR",
    "fr": "EUR",
    "nl": "EUR",
    "za": "ZAR",
    "pl": "PLN",
    "nz": "NZD",
}


def detect_country(location: str) -> str:
    """
    Detect the Adzuna country endpoint from a location.

    Priority:
    1. Explicit country name.
    2. Recognized US state name.
    3. Configured default country.

    Examples:
    Texas -> us
    Texas, USA -> us
    New York, USA -> us
    Bangalore, India -> in
    London, UK -> gb
    """

    normalized = (location or "").strip().lower()

    if not normalized:
        return ADZUNA_COUNTRY

    # First check explicit country names.
    for country_code, patterns in COUNTRY_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, normalized):
                return country_code

    # If no country is specified, check for a US state.
    for state in US_STATES:
        pattern = r"\b" + re.escape(state.lower()) + r"\b"

        if re.search(pattern, normalized):
            return "us"

    # Use configured default only when location is ambiguous.
    return ADZUNA_COUNTRY


def normalize_prediction_flag(value):
    """Convert Adzuna's salary prediction flag into a boolean."""

    if isinstance(value, bool):
        return value

    if isinstance(value, (int, float)):
        if value == 0:
            return False
        if value == 1:
            return True

    if isinstance(value, str):
        normalized = value.strip().lower()

        if normalized in ("0", "false", "no"):
            return False

        if normalized in ("1", "true", "yes"):
            return True

    return None


def normalize_job(raw_job: dict, country: str = None) -> dict:
    """Normalize an Adzuna job into the common project format."""

    company = raw_job.get("company") or {}
    location = raw_job.get("location") or {}
    category = raw_job.get("category") or {}

    api_currency = raw_job.get("salary_currency")

    if isinstance(api_currency, str) and api_currency.strip():
        salary_currency = api_currency.strip().upper()
        currency_source = "API"
    else:
        salary_currency = COUNTRY_CURRENCIES.get(country)
        currency_source = (
            "Country-based fallback"
            if salary_currency
            else "Unknown"
        )

    return {
        "id": str(raw_job.get("id", "")),
        "title": raw_job.get("title", ""),
        "company": company.get("display_name", "Not disclosed"),
        "location": location.get("display_name", "Not disclosed"),
        "description": raw_job.get("description", ""),
        "url": raw_job.get("redirect_url", ""),
        "created": raw_job.get("created"),

        "salary_min": raw_job.get("salary_min"),
        "salary_max": raw_job.get("salary_max"),
        "salary_currency": salary_currency,
        "salary_currency_source": currency_source,
        "salary_is_predicted": normalize_prediction_flag(
            raw_job.get("salary_is_predicted")
        ),

        "contract_type": raw_job.get("contract_type"),
        "contract_time": raw_job.get("contract_time"),
        "category": category.get("label", "Not specified"),
        "source": "Adzuna",
    }


def search_adzuna_jobs(
    query: str,
    location: str,
    results_per_page: int = 50,
    page: int = 1,
) -> dict:
    """
    Search Adzuna for real job advertisements.

    Includes:
    - Dynamic country endpoint.
    - Pagination.
    - Salary normalization.
    - Currency fallback.
    - API error handling.
    """

    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        raise ValueError(
            "Adzuna credentials are missing. Check your configuration."
        )

    if not query or not query.strip():
        raise ValueError("Job search query cannot be empty.")

    if page < 1:
        raise ValueError("Page number must be at least 1.")

    results_per_page = max(
        1,
        min(int(results_per_page), 50)
    )

    country = detect_country(location)

    url = f"{BASE_URL}/jobs/{country}/search/{page}"

    params = {
        "app_id": ADZUNA_APP_ID,
        "app_key": ADZUNA_APP_KEY,
        "results_per_page": results_per_page,
        "what": query.strip(),
        "content-type": "application/json",
    }

    if location and location.strip():
        params["where"] = location.strip()

    try:
        response = requests.get(
            url,
            params=params,
            headers={"Accept": "application/json"},
            timeout=25,
        )

        response.raise_for_status()
        data = response.json()

    except requests.exceptions.Timeout as exc:
        raise RuntimeError(
            "Adzuna API request timed out. Please try again."
        ) from exc

    except requests.exceptions.HTTPError as exc:
        status = (
            exc.response.status_code
            if exc.response is not None
            else "unknown"
        )

        if status == 429:
            message = "Adzuna rate limit reached. Try again later."

        elif status in (401, 403):
            message = (
                "Adzuna rejected the credentials. "
                "Check your API ID and key."
            )

        else:
            message = f"Adzuna returned HTTP error {status}."

        raise RuntimeError(message) from exc

    except requests.exceptions.RequestException as exc:
        raise RuntimeError(
            f"Could not connect to Adzuna: {exc}"
        ) from exc

    except ValueError as exc:
        raise RuntimeError(
            "Adzuna returned an invalid JSON response."
        ) from exc

    if not isinstance(data, dict):
        raise RuntimeError(
            "Adzuna returned an unexpected response format."
        )

    raw_results = data.get("results", [])

    if not isinstance(raw_results, list):
        raise RuntimeError(
            "Adzuna returned an invalid results collection."
        )

    jobs = [
        normalize_job(job, country=country)
        for job in raw_results
        if isinstance(job, dict) and job.get("id")
    ]

    return {
        "query": query.strip(),
        "location": location,
        "country": country,
        "total_available": data.get("count", len(jobs)),
        "returned_count": len(jobs),
        "results_per_page": results_per_page,
        "page": page,
        "jobs": jobs,
    }
