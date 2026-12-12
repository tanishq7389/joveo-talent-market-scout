
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# =========================================================
# 1. COMMON TYPES
# =========================================================

ConfidenceLevel = Literal["High", "Medium", "Low"]


HiringOutlook = Literal[
    "Favourable",
    "Competitive",
    "Hard to fill",
    "Insufficient Data",
]



class StrictBaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# =========================================================
# 2. EMPLOYER AND SKILL MODELS
# =========================================================

class EmployerCount(StrictBaseModel):
    employer: str = Field(description="Name of the hiring employer")
    postings_count: int = Field(ge=1)


class SkillFrequency(StrictBaseModel):
    skill: str = Field(description="Normalized skill name")
    postings_count: int = Field(
        ge=1,
        description="Number of unique postings mentioning this skill",
    )


class SkillCombinationFrequency(StrictBaseModel):
    skills: list[str] = Field(min_length=2)
    postings_count: int = Field(ge=1)


# =========================================================
# 3. COMPENSATION MODEL
# =========================================================

class CompensationStats(StrictBaseModel):
    currency: str = Field(description="Currency code, such as INR or USD")

    salary_period: Literal[
        "hourly",
        "monthly",
        "annual",
        "unknown",
    ]
    currency_source: Literal[
    "API",
    "Country-based fallback",
    "Mixed",
] = "API"

    minimum: Optional[float] = Field(default=None, ge=0)
    percentile_25: Optional[float] = Field(default=None, ge=0)
    median: Optional[float] = Field(default=None, ge=0)
    percentile_75: Optional[float] = Field(default=None, ge=0)
    maximum: Optional[float] = Field(default=None, ge=0)

    postings_disclosing_salary: int = Field(default=0, ge=0)

    salary_disclosure_percentage: float = Field(
        default=0.0,
        ge=0,
        le=100,
    )


# =========================================================
# 4. MARKET METRICS
# =========================================================

class MarketMetrics(StrictBaseModel):
    relevant_postings: int = Field(ge=0)

    recent_postings: int = Field(default=0, ge=0)

    recent_period_days: int = Field(default=30, ge=1)

    top_employers: list[EmployerCount] = Field(default_factory=list)

    compensation: Optional[CompensationStats] = None

    most_requested_skills: list[SkillFrequency] = Field(
        default_factory=list
    )

    skill_combinations: list[SkillCombinationFrequency] = Field(
        default_factory=list
    )

    salary_disclosing_postings: int = Field(default=0, ge=0)

    salary_predicted_postings: int = Field(default=0, ge=0)

    salary_invalid_postings: int = Field(default=0, ge=0)

    salary_disclosure_percentage: float = Field(
        default=0.0,
        ge=0,
        le=100,
    )


# =========================================================
# 5. INSIGHTS
# =========================================================

class MarketInsight(StrictBaseModel):
    title: str
    finding: str
    confidence: ConfidenceLevel
    postings_behind_insight: int = Field(ge=0)
    confidence_reason: str


# =========================================================
# 6. RECOMMENDATIONS
# =========================================================

class Recommendations(StrictBaseModel):
    suggested_job_title: str
    salary_band: Optional[str] = None
    top_skills_for_job_description: list[str] = Field(
        default_factory=list
    )


# =========================================================
# 7. RUN NOTES
# =========================================================

class RunNotes(StrictBaseModel):
    questions_asked: list[str] = Field(default_factory=list)

    answers_received: list[str] = Field(default_factory=list)

    postings_analyzed: int = Field(ge=0)

    assumptions: list[str] = Field(default_factory=list)

    search_retries: int = Field(default=0, ge=0)


# =========================================================
# 8. FINAL MARKET BRIEF
# =========================================================

class MarketBrief(StrictBaseModel):
    role: str

    location: str

    summary: str = Field(
        description="Two to three sentences summarizing the market"
    )

    market_metrics: MarketMetrics

    insights: list[MarketInsight]

    recommendations: Recommendations

    hiring_outlook: HiringOutlook

    hiring_outlook_reason: str

    run_notes: RunNotes
