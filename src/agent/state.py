
from typing import Any, Optional, TypedDict


class HiringRequest(TypedDict):
    """The hiring requirements submitted by the user."""

    role: str
    location: str
    seniority: Optional[str]
    work_mode: Optional[str]
    currency: str


class SearchPlan(TypedDict):
    """The search strategy created by the agent."""

    title_variants: list[str]
    location: str
    date_range_days: int
    target_postings: int


class TalentScoutState(TypedDict, total=False):
    """
    Shared state passed between LangGraph nodes.

    Each field stores information required by a particular
    stage of the Talent Market Scout workflow.
    """

    # 1. Original user request
    hiring_request: HiringRequest

    # 2. Request clarification
    is_request_clear: bool
    clarification_questions: list[str]
    clarification_answers: list[str]
    clarification_completed: bool

    # 3. Search planning
    search_plan: SearchPlan

    # 4. Job collection
    job_postings: list[dict[str, Any]]
    unique_postings_count: int
    search_retry_count: int
    search_limit_reached: bool
    search_error: Optional[str]

    # 5. Market analysis
    market_analysis: dict[str, Any]
    analysis_error: Optional[str]

    # 6. Final structured report
    final_brief: Optional[dict[str, Any]]
    final_markdown: Optional[str]

    # 7. Execution tracking
    status: str
    errors: list[str]

    search_metadata: list[dict[str, Any]]