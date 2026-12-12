
from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import combinations
import re
from typing import Any

from src.models.schemas import (
    CompensationStats,
    EmployerCount,
    MarketMetrics,
    SkillCombinationFrequency,
    SkillFrequency,
)


# =========================================================
# 1. SKILL DICTIONARY AND NORMALIZATION
# =========================================================

SKILL_ALIASES = {
    "python": ["python", "python programming"],
    "sql": ["sql", "structured query language"],
    "excel": ["excel", "microsoft excel"],
    "power bi": ["power bi", "powerbi"],
    "tableau": ["tableau"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "machine learning": ["machine learning", "ml"],
    "deep learning": ["deep learning"],
    "statistics": ["statistics", "statistical analysis"],
    "data visualization": ["data visualization", "data visualisation"],
    "communication": ["communication skills"],
    "aws": ["aws", "amazon web services"],
    "azure": ["azure", "microsoft azure"],
    "google cloud": ["google cloud", "gcp"],
    "postgresql": ["postgresql", "postgres"],
    "mysql": ["mysql"],
    "spark": ["apache spark", "pyspark", "spark"],
    "tensorflow": ["tensorflow"],
    "pytorch": ["pytorch"],
    "nlp": ["natural language processing", "nlp"],
    "git": ["git", "github"],
}


def contains_term(text: str, term: str) -> bool:
    """Check a keyword without matching it inside unrelated words."""

    pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"

    return re.search(
        pattern,
        text,
        flags=re.IGNORECASE,
    ) is not None


def extract_skills(posting: dict[str, Any]) -> set[str]:
    """Extract normalized skills from one job posting."""

    text = " ".join([
        str(posting.get("title") or ""),
        str(posting.get("description") or ""),
    ]).lower()

    found = set()

    for normalized_skill, aliases in SKILL_ALIASES.items():
        if any(contains_term(text, alias) for alias in aliases):
            found.add(normalized_skill)

    return found


# =========================================================
# 2. DATE HANDLING
# =========================================================

def parse_posting_date(value: Any):
    """Parse an ISO-format date safely."""

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


# =========================================================
# 3. PERCENTILE CALCULATION
# =========================================================

def percentile(values: list[float], fraction: float):
    """Calculate a percentile using linear interpolation."""

    if not values:
        return None

    ordered = sorted(values)

    if len(ordered) == 1:
        return round(ordered[0], 2)

    position = (len(ordered) - 1) * fraction

    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)

    weight = position - lower

    result = (
        ordered[lower] * (1 - weight)
        + ordered[upper] * weight
    )

    return round(result, 2)


# =========================================================
# 4. SALARY HANDLING
# =========================================================

def has_salary_information(job: dict[str, Any]) -> bool:
    """Check whether the source record contains salary values."""

    return (
        job.get("salary_min") is not None
        or job.get("salary_max") is not None
    )


def parse_prediction_flag(value):
    """
    Safely interpret Adzuna's salary prediction flag.

    True  = predicted salary
    False = non-predicted salary
    None  = unknown flag
    """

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


def analyze_compensation(
    postings: list[dict[str, Any]],
):
    """
    Calculate comparable compensation statistics.

    Excludes predicted salaries, unknown prediction flags,
    missing currencies, and invalid numeric salary ranges.

    Different currencies are never combined.
    Salary period remains unknown unless independently established.
    """

    salary_records = []

    for job in postings:

        if not has_salary_information(job):
            continue

        prediction_flag = parse_prediction_flag(
            job.get("salary_is_predicted")
        )

        # Only explicitly non-predicted records are eligible.
        if prediction_flag is not False:
            continue

        minimum = job.get("salary_min")
        maximum = job.get("salary_max")
        currency = job.get("salary_currency")

        if not currency:
            continue

        try:
            minimum = (
                float(minimum)
                if minimum is not None
                else None
            )

            maximum = (
                float(maximum)
                if maximum is not None
                else None
            )

        except (ValueError, TypeError):
            continue

        if minimum is not None and minimum < 0:
            continue

        if maximum is not None and maximum < 0:
            continue

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            continue

        if minimum is None and maximum is None:
            continue

        salary_records.append({
            "minimum": minimum,
            "maximum": maximum,
            "currency": str(currency).upper(),
            "currency_source": job.get(
                "salary_currency_source",
                "API",
            ),
        })

    if not salary_records:
        return None

    # Never combine different currencies.
    currencies = {
        record["currency"]
        for record in salary_records
    }

    if len(currencies) != 1:
        return None

    currency = currencies.pop()

    currency_sources = {
        record["currency_source"]
        for record in salary_records
    }

    if len(currency_sources) > 1:
        currency_source = "Mixed"
    else:
        currency_source = currency_sources.pop()

    salary_values = []

    for record in salary_records:
        if record["minimum"] is not None:
            salary_values.append(record["minimum"])

        if record["maximum"] is not None:
            salary_values.append(record["maximum"])

    if not salary_values:
        return None

    return CompensationStats(
        currency=currency,
        currency_source=currency_source,
        salary_period="unknown",
        minimum=round(min(salary_values), 2),
        percentile_25=percentile(salary_values, 0.25),
        median=percentile(salary_values, 0.50),
        percentile_75=percentile(salary_values, 0.75),
        maximum=round(max(salary_values), 2),
        postings_disclosing_salary=len(salary_records),
        salary_disclosure_percentage=round(
            len(salary_records) / len(postings) * 100,
            2,
        ) if postings else 0,
    )


# =========================================================
# 5. COMPLETE MARKET ANALYSIS
# =========================================================

def analyze_market(
    postings: list[dict[str, Any]],
    recent_period_days: int = 30,
) -> MarketMetrics:
    """
    Calculate evidence-based market statistics.

    Processing:
    1. Deduplicate job postings.
    2. Count employers.
    3. Extract skills.
    4. Calculate skill combinations.
    5. Count recent postings.
    6. Measure salary disclosure separately.
    7. Calculate comparable compensation statistics.
    """

    # -----------------------------------------------------
    # A. Deduplicate job postings
    # -----------------------------------------------------

    unique_postings = {}

    for posting in postings:
        posting_id = str(
            posting.get("id") or ""
        ).strip()

        if not posting_id:
            continue

        if posting_id not in unique_postings:
            unique_postings[posting_id] = posting.copy()
            continue

        existing = unique_postings[posting_id]
        incoming = posting.copy()

        for key, value in incoming.items():
            if existing.get(key) in (None, "", []):
                if value not in (None, "", []):
                    existing[key] = value

        old_description = str(
            existing.get("description") or ""
        )

        new_description = str(
            incoming.get("description") or ""
        )

        if len(new_description) > len(old_description):
            existing["description"] = new_description

    jobs = list(unique_postings.values())

    # -----------------------------------------------------
    # B. Employer frequency
    # -----------------------------------------------------

    employer_counts = Counter()

    for job in jobs:
        employer = str(
            job.get("company") or ""
        ).strip()

        if employer and employer.lower() != "not disclosed":
            employer_counts[employer] += 1

    top_employers = [
        EmployerCount(
            employer=name,
            postings_count=count,
        )
        for name, count in employer_counts.most_common(10)
    ]

    # -----------------------------------------------------
    # C. Skill frequency and per-posting skill sets
    # -----------------------------------------------------

    skill_counts = Counter()
    posting_skill_sets = []

    for job in jobs:
        skills_in_posting = extract_skills(job)

        # Each skill is counted once per unique posting.
        skill_counts.update(skills_in_posting)
        posting_skill_sets.append(skills_in_posting)

    most_requested_skills = [
        SkillFrequency(
            skill=skill,
            postings_count=count,
        )
        for skill, count in skill_counts.most_common(15)
    ]

    # -----------------------------------------------------
    # D. Skill combinations
    # -----------------------------------------------------

    combination_counts = Counter()

    for skills in posting_skill_sets:
        for skill_pair in combinations(sorted(skills), 2):
            combination_counts[skill_pair] += 1

    skill_combinations = [
        SkillCombinationFrequency(
            skills=list(skill_pair),
            postings_count=count,
        )
        for skill_pair, count in combination_counts.most_common(10)
    ]

    # -----------------------------------------------------
    # E. Recent job postings
    # -----------------------------------------------------

    now = datetime.now(timezone.utc)

    cutoff = now - timedelta(
        days=recent_period_days
    )

    recent_count = 0

    for job in jobs:
        posting_date = parse_posting_date(
            job.get("created")
        )

        if (
            posting_date is not None
            and cutoff <= posting_date <= now
        ):
            recent_count += 1

    # -----------------------------------------------------
    # F. Salary disclosure and validation
    # -----------------------------------------------------

    salary_disclosing_jobs = []
    predicted_salary_jobs = []
    invalid_salary_jobs = []

    for job in jobs:

        if not has_salary_information(job):
            continue

        prediction_flag = parse_prediction_flag(
            job.get("salary_is_predicted")
        )

        if prediction_flag is True:
            predicted_salary_jobs.append(job)
            continue

        if prediction_flag is None:
            invalid_salary_jobs.append(job)
            continue

        # Count non-predicted salary disclosures even when
        # currency or numeric validation later fails.
        salary_disclosing_jobs.append(job)

        minimum = job.get("salary_min")
        maximum = job.get("salary_max")
        currency = job.get("salary_currency")

        try:
            minimum = (
                float(minimum)
                if minimum is not None
                else None
            )

            maximum = (
                float(maximum)
                if maximum is not None
                else None
            )

            invalid = (
                not currency
                or (minimum is not None and minimum < 0)
                or (maximum is not None and maximum < 0)
                or (
                    minimum is not None
                    and maximum is not None
                    and minimum > maximum
                )
                or (
                    minimum is None
                    and maximum is None
                )
            )

        except (ValueError, TypeError):
            invalid = True

        if invalid:
            invalid_salary_jobs.append(job)

    salary_disclosure_percentage = (
        round(
            len(salary_disclosing_jobs) / len(jobs) * 100,
            2,
        )
        if jobs
        else 0.0
    )

    # -----------------------------------------------------
    # G. Comparable compensation statistics
    # -----------------------------------------------------

    compensation = analyze_compensation(jobs)

    # -----------------------------------------------------
    # H. Return structured market metrics
    # -----------------------------------------------------

    return MarketMetrics(
        relevant_postings=len(jobs),
        recent_postings=recent_count,
        recent_period_days=recent_period_days,
        top_employers=top_employers,
        compensation=compensation,
        most_requested_skills=most_requested_skills,
        skill_combinations=skill_combinations,
        salary_disclosing_postings=len(salary_disclosing_jobs),
        salary_predicted_postings=len(predicted_salary_jobs),
        salary_invalid_postings=len(invalid_salary_jobs),
        salary_disclosure_percentage=salary_disclosure_percentage,
    )
