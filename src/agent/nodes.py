
import json
from typing import Any

from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import interrupt

from src.agent.state import TalentScoutState
from src.agent.llm import llm, llm_with_tools, get_structured_llm
from src.agent.prompts import (
    CLARIFICATION_SYSTEM_PROMPT,
    SEARCH_PLANNING_SYSTEM_PROMPT,
    TOOL_USAGE_SYSTEM_PROMPT,
    FINAL_REPORT_SYSTEM_PROMPT,
)
from src.api.tools import search_jobs
from src.analysis.market_analyzer import analyze_market
from src.models.schemas import MarketBrief
from src.config import (
    TARGET_POSTINGS,
    MIN_POSTINGS,
    MAX_SEARCH_RETRIES,
)


# =========================================================
# INTERNAL STRUCTURED-OUTPUT MODELS
# =========================================================

class RequestAssessment(BaseModel):
    is_clear: bool = Field(
        description="Whether the hiring request is sufficiently clear."
    )
    questions: list[str] = Field(
        default_factory=list,
        description="Up to three targeted clarification questions."
    )


class SearchPlanOutput(BaseModel):
    title_variants: list[str] = Field(
        description="Relevant alternative job titles."
    )
    location: str
    date_range_days: int = Field(default=30, ge=1, le=365)
    target_postings: int = Field(ge=1)


# =========================================================
# SHARED HELPERS
# =========================================================

def merge_job_postings(
    existing_jobs: list[dict[str, Any]],
    new_jobs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge postings by API ID and retain the more complete record."""

    unique_jobs: dict[str, dict[str, Any]] = {}

    for job in existing_jobs + new_jobs:
        job_id = str(job.get("id", "")).strip()

        if not job_id:
            continue

        if job_id not in unique_jobs:
            unique_jobs[job_id] = dict(job)
            continue

        existing = unique_jobs[job_id]

        for key, value in job.items():
            if existing.get(key) in (None, "", []):
                if value not in (None, "", []):
                    existing[key] = value

        old_description = str(existing.get("description") or "")
        new_description = str(job.get("description") or "")

        if len(new_description) > len(old_description):
            existing["description"] = new_description

    return list(unique_jobs.values())


def _parse_tool_result(result: Any) -> dict[str, Any]:
    """Convert a LangChain tool result into a dictionary."""

    if isinstance(result, dict):
        return result

    if isinstance(result, str):
        parsed = json.loads(result)

        if isinstance(parsed, dict):
            return parsed

    raise ValueError("The jobs API tool returned an invalid response.")


def _record_search_metadata(
    metadata: list[dict[str, Any]],
    query: str,
    page: int,
    result_data: dict[str, Any],
) -> None:
    """Save factual information about one API page request."""

    metadata.append({
        "query": query,
        "page": page,
        "returned_count": result_data.get("returned_count", 0),
        "total_available": result_data.get("total_available"),
        "country": result_data.get("country"),
        "location": result_data.get("location"),
    })


def _format_number(value: Any) -> str:
    """Format numeric values for a readable report."""

    if value is None:
        return "Not available"

    if isinstance(value, (int, float)):
        return f"{value:,.2f}".rstrip("0").rstrip(".")

    return str(value)


def _calculate_employer_concentration(
    metrics: dict[str, Any],
) -> dict[str, Any]:
    """
    Calculate employer shares from the available top-employer counts.

    The top-three share is a lower bound when employers outside
    the displayed top ten are not represented in the input.
    """

    total_postings = int(
        metrics.get("relevant_postings", 0) or 0
    )

    employers = metrics.get("top_employers", []) or []

    if total_postings <= 0 or not employers:
        return {
            "top_employer": None,
            "top_employer_count": 0,
            "top_employer_share_percentage": 0.0,
            "top_three_count": 0,
            "top_three_share_percentage": 0.0,
            "interpretation": "Insufficient employer data",
        }

    counts = [
        int(item.get("postings_count", 0) or 0)
        for item in employers
    ]

    top_count = counts[0] if counts else 0
    top_three_count = sum(counts[:3])

    top_share = round(
        top_count / total_postings * 100,
        2,
    )

    top_three_share = round(
        top_three_count / total_postings * 100,
        2,
    )

    # Conservative language: this is a descriptive indicator,
    # not a formal market concentration index.
    if top_three_share >= 50:
        interpretation = "The top three listed employers account for at least half of the sample."
    elif top_three_share >= 30:
        interpretation = "The top three listed employers account for a notable share of the sample."
    else:
        interpretation = "The sample is distributed across multiple employers; the leading employer alone does not establish high concentration."

    return {
        "top_employer": employers[0].get("employer"),
        "top_employer_count": top_count,
        "top_employer_share_percentage": top_share,
        "top_three_count": top_three_count,
        "top_three_share_percentage": top_three_share,
        "interpretation": interpretation,
    }


# =========================================================
# NODE 1: ASSESS THE HIRING REQUEST
# =========================================================

def assess_request_node(state: TalentScoutState) -> dict:
    """Use Gemini to decide whether clarification is needed."""

    request = state["hiring_request"]

    structured_llm = get_structured_llm(RequestAssessment)

    try:
        assessment = structured_llm.invoke([
            SystemMessage(content=CLARIFICATION_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    "Assess this hiring request:\n"
                    + json.dumps(request, ensure_ascii=False)
                )
            ),
        ])

        is_clear = assessment.is_clear
        questions = assessment.questions[:3]

    except Exception as exc:
        # Safe fallback: continue if role and location are present.
        is_clear = bool(
            request.get("role", "").strip()
            and request.get("location", "").strip()
        )
        questions = []

        print(f"Request assessment fallback used: {exc}")

    if is_clear:
        questions = []

    return {
        "is_request_clear": is_clear,
        "clarification_questions": questions,
        "clarification_completed": is_clear,
        "status": "request_assessed",
    }


# =========================================================
# NODE 2: HUMAN-IN-THE-LOOP CLARIFICATION
# =========================================================

def clarify_request_node(state: TalentScoutState) -> dict:
    """Pause the graph and wait for recruiter answers."""

    questions = state.get("clarification_questions", [])

    answers = interrupt({
        "type": "clarification",
        "message": "Please clarify the following hiring requirements.",
        "questions": questions,
        "current_request": state["hiring_request"],
    })

    if not isinstance(answers, dict):
        raise ValueError(
            "Clarification answers must be provided as a dictionary."
        )

    updated_request = dict(state["hiring_request"])

    allowed_fields = {
        "role",
        "location",
        "seniority",
        "work_mode",
        "currency",
    }

    for key, value in answers.items():
        if key in allowed_fields and value is not None:
            updated_request[key] = str(value).strip()

    if not updated_request.get("role", "").strip():
        raise ValueError("Job role cannot be empty after clarification.")

    if not updated_request.get("location", "").strip():
        raise ValueError("Location cannot be empty after clarification.")

    recorded_answers = [
        f"{key}: {value}"
        for key, value in answers.items()
        if key in allowed_fields
    ]

    return {
        "hiring_request": updated_request,
        "clarification_answers": recorded_answers,
        "clarification_completed": True,
        "status": "clarification_completed",
    }


# =========================================================
# NODE 3: CREATE THE SEARCH PLAN
# =========================================================

def create_search_plan_node(state: TalentScoutState) -> dict:
    """Generate job-title variations and search parameters."""

    request = state["hiring_request"]

    structured_llm = get_structured_llm(SearchPlanOutput)

    prompt = (
        f"Hiring request:\n"
        f"{json.dumps(request, ensure_ascii=False)}\n\n"
        f"Target posting count: {TARGET_POSTINGS}\n"
        "Create a relevant search plan. "
        "Preserve the requested location. "
        "Use closely related job titles only."
    )

    plan = structured_llm.invoke([
        SystemMessage(content=SEARCH_PLANNING_SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ])

    title_variants = [request["role"]]

    for title in plan.title_variants:
        cleaned_title = title.strip()

        if cleaned_title and cleaned_title.lower() not in {
            item.lower() for item in title_variants
        }:
            title_variants.append(cleaned_title)

    title_variants = title_variants[:5]

    search_plan = {
        "title_variants": title_variants,
        "location": request["location"],
        "date_range_days": plan.date_range_days,
        "target_postings": TARGET_POSTINGS,
    }

    return {
        "search_plan": search_plan,
        "status": "search_plan_created",
    }


# =========================================================
# NODE 4: FETCH JOBS USING THE LANGCHAIN TOOL
# =========================================================

def fetch_jobs_node(state: TalentScoutState) -> dict:
    """
    Ask Gemini to select job-search queries using the bound
    LangChain tool, then retrieve real postings through Adzuna.

    Pagination continues until the target is reached or the
    API has no more pages for the selected queries.
    """

    plan = state["search_plan"]

    title_variants = plan["title_variants"]
    location = plan["location"]

    existing_jobs = state.get("job_postings", [])
    existing_metadata = state.get("search_metadata", [])

    messages = [
        SystemMessage(content=TOOL_USAGE_SYSTEM_PROMPT),
        HumanMessage(
            content=(
                "Search for real job postings using the search_jobs tool.\n"
                f"Location: {location}\n"
                f"Relevant job titles: {title_variants}\n"
                "Use up to 50 results per page. "
                "Select relevant title queries. "
                "Do not invent search results."
            )
        ),
    ]

    response = llm_with_tools.invoke(messages)

    requested_queries = []

    if response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] != search_jobs.name:
                continue

            query = str(
                tool_call["args"].get("query", "")
            ).strip()

            if query and query.lower() not in {
                item.lower() for item in requested_queries
            }:
                requested_queries.append(query)

    # Fallback: use search-plan titles if Gemini does not request a tool.
    if not requested_queries:
        requested_queries = list(title_variants)

    collected_jobs: list[dict[str, Any]] = []
    new_metadata: list[dict[str, Any]] = []

    current_jobs = merge_job_postings(existing_jobs, [])

    for query in requested_queries:

        if len(current_jobs) >= TARGET_POSTINGS:
            break

        page = 1

        while len(current_jobs) < TARGET_POSTINGS:

            arguments = {
                "query": query,
                "location": location,
                "results_per_page": 50,
                "page": page,
            }

            result = search_jobs.invoke(arguments)
            result_data = _parse_tool_result(result)

            page_jobs = result_data.get("jobs", [])

            if not isinstance(page_jobs, list):
                raise ValueError(
                    "The jobs API response did not contain a valid jobs list."
                )

            collected_jobs.extend(page_jobs)

            current_jobs = merge_job_postings(
                current_jobs,
                page_jobs,
            )

            _record_search_metadata(
                new_metadata,
                query,
                page,
                result_data,
            )

            returned_count = int(
                result_data.get("returned_count", len(page_jobs)) or 0
            )

            total_available = result_data.get("total_available")

            if returned_count == 0 or not page_jobs:
                break

            if total_available is not None:
                try:
                    if page * 50 >= int(total_available):
                        break
                except (TypeError, ValueError):
                    pass

            page += 1

    merged_jobs = merge_job_postings(
        existing_jobs,
        collected_jobs,
    )

    return {
        "job_postings": merged_jobs,
        "unique_postings_count": len(merged_jobs),
        "search_metadata": existing_metadata + new_metadata,
        "search_error": None,
        "status": "jobs_fetched",
    }


# =========================================================
# NODE 5: RECORD SEARCH FAILURE
# =========================================================

def record_search_error_node(state: TalentScoutState) -> dict:
    """Record a search failure without inventing results."""

    error_message = state.get("search_error") or (
        "The job search did not return usable results."
    )

    return {
        "job_postings": state.get("job_postings", []),
        "unique_postings_count": state.get(
            "unique_postings_count", 0
        ),
        "errors": state.get("errors", []) + [error_message],
        "status": "search_failed",
    }


# =========================================================
# NODE 6: CHECK THE NUMBER OF UNIQUE POSTINGS
# =========================================================

def check_postings_node(state: TalentScoutState) -> dict:
    """Check whether the target has been reached."""

    count = state.get("unique_postings_count", 0)
    retries = state.get("search_retry_count", 0)

    target_reached = count >= TARGET_POSTINGS
    limit_reached = retries >= MAX_SEARCH_RETRIES

    if target_reached:
        status = "target_postings_reached"
    elif limit_reached:
        status = "search_limit_reached"
    elif count >= MIN_POSTINGS:
        status = "minimum_postings_found_more_needed"
    else:
        status = "more_postings_needed"

    return {
        "search_limit_reached": limit_reached,
        "status": status,
    }


# =========================================================
# NODE 7: BROADEN THE SEARCH PLAN
# =========================================================

def broaden_search_plan_node(state: TalentScoutState) -> dict:
    """Ask Gemini for additional relevant job-title variations."""

    current_plan = state["search_plan"]
    request = state["hiring_request"]

    prompt = f"""
Original role: {request['role']}
Location: {request['location']}

Existing search titles:
{current_plan['title_variants']}

Suggest additional relevant job-title variations to find
more postings for the same occupation.

Avoid unrelated professions.
Do not repeat existing titles.
Preserve the original hiring location.
"""

    structured_llm = get_structured_llm(SearchPlanOutput)

    expanded = structured_llm.invoke([
        SystemMessage(content=SEARCH_PLANNING_SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ])

    existing = list(current_plan["title_variants"])
    existing_lower = {title.lower() for title in existing}

    for title in expanded.title_variants:
        cleaned_title = title.strip()

        if cleaned_title and cleaned_title.lower() not in existing_lower:
            existing.append(cleaned_title)
            existing_lower.add(cleaned_title.lower())

    updated_plan = dict(current_plan)
    updated_plan["title_variants"] = existing[:8]

    return {
        "search_plan": updated_plan,
        "search_retry_count": state.get("search_retry_count", 0) + 1,
        "status": "search_plan_broadened",
    }


# =========================================================
# SAFE FETCH WRAPPER
# =========================================================

def safe_fetch_jobs_node(state: TalentScoutState) -> dict:
    """Run job retrieval while preserving previous successful results."""

    try:
        return fetch_jobs_node(state)

    except Exception as exc:
        error_message = str(exc)

        print(f"Job search failed: {error_message}")

        return {
            "search_error": error_message,
            "errors": state.get("errors", []) + [error_message],
            "job_postings": state.get("job_postings", []),
            "unique_postings_count": state.get(
                "unique_postings_count", 0
            ),
            "status": "search_failed",
        }


# =========================================================
# NODE 8: ANALYZE THE MARKET
# =========================================================

def analyze_market_node(state: TalentScoutState) -> dict:
    """Calculate market statistics using deterministic Python logic."""

    postings = state.get("job_postings", [])

    metrics = analyze_market(
        postings=postings,
        recent_period_days=30,
    )

    return {
        "market_analysis": metrics.model_dump(),
        "analysis_error": None,
        "status": "market_analyzed",
    }


# =========================================================
# MARKDOWN REPORT GENERATOR
# =========================================================

def build_markdown_report(
    brief: MarketBrief,
    search_metadata: list[dict[str, Any]] | None = None,
) -> str:
    """Convert the validated market brief into readable Markdown."""

    metrics = brief.market_metrics
    compensation = metrics.compensation
    metrics_data = metrics.model_dump()

    employer_concentration = _calculate_employer_concentration(
        metrics_data
    )

    lines = [
        "# Talent Market Scout — Market Brief",
        "",
        f"**Role:** {brief.role}",
        f"**Location:** {brief.location}",
        "",
        "## Executive Summary",
        "",
        brief.summary,
        "",
        "## Market Snapshot",
        "",
        f"- Unique relevant postings: {metrics.relevant_postings}",
        (
            f"- Recent postings in the last "
            f"{metrics.recent_period_days} days: "
            f"{metrics.recent_postings}"
        ),
        (
            f"- Top employer share: "
            f"{employer_concentration['top_employer_share_percentage']}%"
        ),
        (
            f"- Top three listed employers' combined share: "
            f"{employer_concentration['top_three_share_percentage']}%"
        ),
        (
            f"- Employer distribution interpretation: "
            f"{employer_concentration['interpretation']}"
        ),
        "",
        "## Top Hiring Employers",
        "",
    ]

    if metrics.top_employers:
        for employer in metrics.top_employers:
            share = (
                employer.postings_count / metrics.relevant_postings * 100
                if metrics.relevant_postings
                else 0
            )

            lines.append(
                f"- {employer.employer}: "
                f"{employer.postings_count} postings "
                f"({share:.1f}% of retrieved postings)"
            )
    else:
        lines.append("- Employer information was unavailable.")

    lines.extend([
        "",
        "## Most Requested Skills",
        "",
        (
            "Counts represent unique retrieved postings mentioning "
            "each normalized skill. A posting may mention more than "
            "one skill."
        ),
        "",
    ])

    if metrics.most_requested_skills:
        for skill in metrics.most_requested_skills:
            share = (
                skill.postings_count / metrics.relevant_postings * 100
                if metrics.relevant_postings
                else 0
            )

            lines.append(
                f"- {skill.skill}: {skill.postings_count} postings "
                f"({share:.1f}% of retrieved postings)"
            )
    else:
        lines.append("- No skills could be reliably extracted.")

    lines.extend([
        "",
        "## Frequently Co-occurring Skills",
        "",
        (
            "These counts represent unique postings that mention "
            "the listed skills together. They are not calculated "
            "by adding individual skill frequencies."
        ),
        "",
    ])

    if metrics.skill_combinations:
        for combination in metrics.skill_combinations:
            skill_names = " + ".join(combination.skills)

            lines.append(
                f"- **{skill_names}:** "
                f"{combination.postings_count} postings"
            )
    else:
        lines.append(
            "- No sufficiently supported skill combinations were found."
        )

    lines.extend([
        "",
        "## Salary Disclosure",
        "",
        (
            f"- Postings with non-predicted salary information: "
            f"{metrics.salary_disclosing_postings}"
        ),
        (
            f"- Postings with predicted salary information: "
            f"{metrics.salary_predicted_postings}"
        ),
        (
            f"- Postings with invalid or unusable salary information: "
            f"{metrics.salary_invalid_postings}"
        ),
        (
            f"- Non-predicted salary disclosure rate: "
            f"{_format_number(metrics.salary_disclosure_percentage)}%"
        ),
        (
            "The disclosure rate is calculated from retrieved unique "
            "postings. Predicted salary records are reported separately."
        ),
        "",
        "## Compensation Analysis",
        "",
    ])

    if compensation:
        lines.extend([
            f"- Currency: {compensation.currency}",
            f"- Currency source: {compensation.currency_source}",
            f"- Salary period: {compensation.salary_period}",
            f"- Minimum observed value: {_format_number(compensation.minimum)}",
            f"- 25th percentile: {_format_number(compensation.percentile_25)}",
            f"- Median: {_format_number(compensation.median)}",
            f"- 75th percentile: {_format_number(compensation.percentile_75)}",
            f"- Maximum observed value: {_format_number(compensation.maximum)}",
            (
                f"- Usable salary records: "
                f"{compensation.postings_disclosing_salary}"
            ),
            (
                f"- Share of postings represented by usable salary records: "
                f"{_format_number(compensation.salary_disclosure_percentage)}%"
            ),
            (
                "- These statistics describe the usable salary records "
                "in this retrieved sample; they are not a guaranteed "
                "market-wide salary benchmark."
            ),
            (
                "- Percentiles are calculated across reported minimum "
                "and maximum salary endpoints. They are not percentiles "
                "of one midpoint or one observed offer per job posting."
            ),
        ])

        if compensation.currency_source == "Country-based fallback":
            lines.append(
                "- Currency is inferred from the Adzuna country endpoint, "
                "not explicitly supplied on each job record."
            )
        elif compensation.currency_source == "Mixed":
            lines.append(
                "- Currency provenance differs across usable records."
            )
    else:
        lines.append(
            "A reliable compensation summary could not be calculated "
            "from the available salary records. This may occur when "
            "salary values are missing, invalid, predicted, or use "
            "incompatible currencies. It does not establish that "
            "every retrieved posting lacked salary information."
        )

    lines.extend([
        "",
        "## Market Insights",
        "",
    ])

    for insight in brief.insights:
        lines.extend([
            f"### {insight.title}",
            "",
            insight.finding,
            "",
            f"- Confidence: {insight.confidence}",
            (
                f"- Postings behind insight: "
                f"{insight.postings_behind_insight}"
            ),
            (
                f"- Confidence rationale: "
                f"{insight.confidence_reason}"
            ),
            "",
        ])

    lines.extend([
        "## Recommendations",
        "",
        (
            f"- Suggested job title: "
            f"{brief.recommendations.suggested_job_title}"
        ),
        (
            f"- Suggested salary band: "
            f"{brief.recommendations.salary_band or 'Insufficient evidence'}"
        ),
        "- Skills to consider for the job description:",
    ])

    if brief.recommendations.top_skills_for_job_description:
        for skill in brief.recommendations.top_skills_for_job_description:
            lines.append(f"  - {skill}")
    else:
        lines.append("  - No reliable skill recommendations available.")

    lines.extend([
        "",
        (
            "Recommendation caveat: Skill frequencies describe mentions "
            "in the retrieved sample. They do not establish that a skill "
            "is mandatory for every role at this seniority."
        ),
        "",
        "## Hiring Outlook",
        "",
        f"**{brief.hiring_outlook}**",
        "",
        brief.hiring_outlook_reason,
        "",
        (
            "*Interpretation note: This is an indicative, demand-side "
            "assessment based on observed job advertisements. The data "
            "does not directly measure candidate supply, candidate "
            "availability, or time-to-fill.*"
        ),
    ])

    lines.extend([
        "",
        "## Run Notes",
        "",
        f"- Postings analyzed: {brief.run_notes.postings_analyzed}",
        f"- Search retries: {brief.run_notes.search_retries}",
        "",
        "### Clarification Questions",
        "",
    ])

    for question in brief.run_notes.questions_asked:
        lines.append(f"- {question}")

    if not brief.run_notes.questions_asked:
        lines.append("- No clarification questions were required.")

    lines.extend([
        "",
        "### Clarification Answers",
        "",
    ])

    for answer in brief.run_notes.answers_received:
        lines.append(f"- {answer}")

    if not brief.run_notes.answers_received:
        lines.append("- No clarification answers were required.")

    lines.extend([
        "",
        "### Assumptions and Limitations",
        "",
    ])

    for assumption in brief.run_notes.assumptions:
        lines.append(f"- {assumption}")

    if not brief.run_notes.assumptions:
        lines.append("- No additional assumptions recorded.")

    lines.extend([
        "",
        "### Search Coverage",
        "",
    ])

    if search_metadata:
        lines.append(
            f"- API page requests recorded: {len(search_metadata)}"
        )

        for index, item in enumerate(search_metadata, start=1):
            details = []

            for key in (
                "query",
                "page",
                "returned_count",
                "total_available",
                "country",
                "location",
            ):
                value = item.get(key)

                if value is not None:
                    readable_key = key.replace("_", " ").title()
                    details.append(f"{readable_key}: {value}")

            if details:
                lines.append(
                    f"- Request {index}: " + " | ".join(details)
                )
    else:
        lines.append("- Search metadata was not recorded for this run.")

    lines.extend([
        "",
        (
            "- Date filtering: The search plan records a requested date "
            "range, but the current Adzuna connector does not apply that "
            "range as an API filter. Recent-posting counts are calculated "
            "separately from posting dates."
        ),
        "",
        "---",
        (
            "*Generated by the Talent Market Scout Agent. Findings are "
            "based on the job postings retrieved for this run and should "
            "not be treated as a complete census of the hiring market.*"
        ),
    ])

    return "\n".join(lines)


# =========================================================
# ZERO-POSTING REPORT: DETERMINISTIC SAFEGUARD
# =========================================================

def build_insufficient_data_report(
    state: TalentScoutState,
    metrics: dict[str, Any],
) -> dict:
    """Build a report without Gemini when zero postings are available."""

    request = state.get("hiring_request", {})

    role = request.get("role", "Not specified")
    location = request.get("location", "Not specified")

    run_notes = {
        "questions_asked": state.get(
            "clarification_questions", []
        ),
        "answers_received": state.get(
            "clarification_answers", []
        ),
        "postings_analyzed": 0,
        "assumptions": [
            "No relevant job postings were retrieved during this search.",
            (
                "Zero retrieved postings do not prove that no jobs "
                "exist in the hiring market."
            ),
            (
                "Candidate availability, candidate competition, and "
                "time-to-fill cannot be inferred."
            ),
            (
                "Compensation and skill recommendations cannot be "
                "established without posting evidence."
            ),
            (
                "The requested date range is not necessarily applied "
                "as an API-side date filter."
            ),
        ] + [
            f"Search issue: {error}"
            for error in state.get("errors", [])
        ],
        "search_retries": state.get("search_retry_count", 0),
    }

    report_data = {
        "role": role,
        "location": location,
        "summary": (
            f"No relevant job postings were retrieved for "
            f"{role} in {location}. Therefore, there is insufficient "
            "posting evidence to assess employer demand, requested "
            "skills, compensation, or the hiring outlook."
        ),
        "market_metrics": metrics,
        "insights": [
            {
                "title": "Insufficient Job Posting Evidence",
                "finding": (
                    "The search retrieved zero relevant postings. "
                    "This means the available search evidence is "
                    "insufficient to draw conclusions about the "
                    "hiring market. It does not establish that "
                    "no jobs exist in the location."
                ),
                "confidence": "High",
                "postings_behind_insight": 0,
                "confidence_reason": (
                    "The zero retrieved-posting count is directly "
                    "supported by the search results. Confidence "
                    "applies only to the observed search outcome, "
                    "not to the entire hiring market."
                ),
            }
        ],
        "recommendations": {
            "suggested_job_title": role,
            "salary_band": None,
            "top_skills_for_job_description": [],
        },
        "hiring_outlook": "Insufficient Data",
        "hiring_outlook_reason": (
            "No relevant postings were retrieved, so the available "
            "evidence cannot support a hiring outlook. Zero retrieved "
            "postings must not be interpreted as low demand, high "
            "candidate availability, or hiring difficulty."
        ),
        "run_notes": run_notes,
    }

    validated_brief = MarketBrief.model_validate(report_data)

    markdown_report = build_markdown_report(
        validated_brief,
        search_metadata=state.get("search_metadata", []),
    )

    return {
        "final_brief": validated_brief.model_dump(),
        "final_markdown": markdown_report,
        "status": "report_generated_insufficient_data",
    }


# =========================================================
# NODE 9: GENERATE THE FINAL STRUCTURED REPORT
# =========================================================

def build_report_node(state: TalentScoutState) -> dict:
    """
    Generate a Pydantic-validated report using Gemini.

    Python supplies all market statistics and workflow metadata.
    Gemini supplies interpretation and narrative only.
    """

    postings = state.get("job_postings", [])
    metrics = state.get("market_analysis", {})
    request = state.get("hiring_request", {})
    search_metadata = state.get("search_metadata", [])
    search_errors = state.get("errors", [])

    relevant_postings = metrics.get(
        "relevant_postings",
        len(postings),
    )

    if relevant_postings == 0:
        return build_insufficient_data_report(
            state=state,
            metrics=metrics,
        )

    employer_concentration = _calculate_employer_concentration(
        metrics
    )

    evidence = {
        "hiring_request": request,
        "search_plan": state.get("search_plan", {}),
        "market_metrics": metrics,
        "employer_concentration": employer_concentration,
        "number_of_postings_analyzed": len(postings),
        "search_metadata": search_metadata,
        "search_errors": search_errors,
    }

    structured_llm = get_structured_llm(MarketBrief)

    report_instructions = """
IMPORTANT REPORT RULES:

1. Use only the supplied evidence and calculated metrics.
2. Never invent employers, salary values, posting counts, skills,
   skill frequencies, or market findings.
3. The market_metrics field MUST exactly reflect the supplied
   calculated metrics. Do not modify or recalculate them.
4. If evidence is insufficient, explicitly communicate that limitation.
5. Do not describe a skill as common, frequent, or highly demanded
   unless its supplied posting count supports that conclusion.
6. Confidence must reflect both quantity and quality of evidence.
7. Explain the reason for each confidence level.
8. Choose exactly one supported hiring outlook:
   Favourable, Competitive, Hard to fill, or Insufficient Data.
9. Do not infer candidate availability, candidate competition,
   or time-to-fill from job-advertisement volume alone.

EMPLOYER ANALYSIS:
10. Use the supplied employer counts and employer-share calculations.
11. Do not call the market highly concentrated merely because
    one employer is ranked first.
12. Describe the top employer's share and top-three share accurately.
13. The top-three share is based on the listed top employers and
    should not be represented as a formal concentration index.
14. Do not claim that a small employer share represents market dominance.

SKILL ANALYSIS:
15. Skill counts represent retrieved unique postings mentioning
    normalized terms. They are not a complete list of required skills.
16. Do not claim that a skill is mandatory for all employers.
17. Recommendations should prioritize skills supported by the
    observed posting counts and acknowledge small sample frequencies.
18. Do not infer candidate proficiency or skill supply from job ads.

SALARY ANALYSIS:
19. Do not assume a salary period when it is unknown.
20. A null compensation object means a reliable compensation summary
    could not be calculated. It does not prove zero salary disclosures.
21. Distinguish non-predicted salary disclosures from predicted salaries.
22. Do not invent salary recommendations when compensation evidence
    is insufficient, invalid, or incomparable.
23. Clearly state the number of usable salary records.
24. Treat salary statistics as sample observations, not guaranteed
    market-wide salary benchmarks.
25. Respect the supplied currency source and do not claim that
    country-based fallback currency was explicitly provided by employers.

SEARCH AND EVIDENCE:
26. For combined skills, use only supplied co-occurrence counts.
27. Distinguish observed posting counts from conclusions about
    the entire hiring market.
28. The search plan's date range has not necessarily been applied
    as an API filter. Do not claim every retrieved job falls within it.
29. Describe recent-posting counts using their actual calculated period.
30. Disclose search errors, partial retrieval, and retry limitations
    when these are present in the supplied evidence.
31. If zero relevant postings were retrieved, hiring_outlook must be
    Insufficient Data. Do not invent market findings.
32. Recommendations must be supported by the supplied evidence.
"""

    messages = [
        SystemMessage(
            content=(
                FINAL_REPORT_SYSTEM_PROMPT
                + "\n\n"
                + report_instructions
            )
        ),
        HumanMessage(
            content=(
                "Generate the structured talent market brief "
                "from this evidence:\n"
                + json.dumps(
                    evidence,
                    ensure_ascii=False,
                    default=str,
                )
            )
        ),
    ]

    generated_brief = structured_llm.invoke(messages)

    generated_data = generated_brief.model_dump()

    # Python-calculated metrics always replace model-generated metrics.
    generated_data["market_metrics"] = metrics

    assumptions = [
        "Market statistics are calculated from retrieved unique postings.",
        "Retrieved postings may not represent the entire hiring market.",
        "Salary period is marked unknown unless independently established.",
        (
            "Job advertisement volume alone does not measure "
            "the available candidate supply."
        ),
        (
            "Compensation statistics are omitted when the available "
            "salary records cannot be compared reliably."
        ),
        (
            "The requested search-plan date range is recorded, but "
            "the current Adzuna connector does not apply it as an "
            "API-side date filter."
        ),
        (
            "Recent-posting counts are calculated separately using "
            "posting dates and the configured recent period."
        ),
    ]

    assumptions.extend(
        f"Search issue: {error}"
        for error in search_errors
    )

    generated_data["run_notes"] = {
        "questions_asked": state.get(
            "clarification_questions", []
        ),
        "answers_received": state.get(
            "clarification_answers", []
        ),
        "postings_analyzed": len(postings),
        "assumptions": assumptions,
        "search_retries": state.get("search_retry_count", 0),
    }

    validated_brief = MarketBrief.model_validate(generated_data)

    markdown_report = build_markdown_report(
        validated_brief,
        search_metadata=search_metadata,
    )

    return {
        "final_brief": validated_brief.model_dump(),
        "final_markdown": markdown_report,
        "status": "report_generated",
    }
