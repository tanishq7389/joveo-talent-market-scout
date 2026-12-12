# Architecture and State Design

## Graph state

`TalentScoutState` is the shared typed state passed between LangGraph nodes.

| Field | Purpose |
|---|---|
| `hiring_request` | Role, location, seniority, work mode, currency |
| `is_request_clear` | Routes to planning or clarification |
| `clarification_questions` | Questions presented at the interrupt |
| `clarification_answers` | Human responses recorded for the report |
| `clarification_completed` | Tracks completion of the human step |
| `search_plan` | Title variants, location, date-window metadata, target |
| `job_postings` | Normalized job records retrieved from Adzuna |
| `unique_postings_count` | Deduplicated posting count |
| `search_retry_count` | Number of broadening cycles |
| `search_limit_reached` | Stops repeated broadening |
| `search_error` / `errors` | Search failure information |
| `search_metadata` | Query, page, country, returned and available counts |
| `market_analysis` | Deterministic Python metrics |
| `final_brief` | Pydantic-validated report serialized as a dictionary |
| `final_markdown` | Human-readable report |

## Nodes and routing

1. `assess_request_node`: structured request assessment.
2. `clarify_request_node`: `interrupt()` pauses execution until the recruiter responds.
3. `create_search_plan_node`: creates related title variants.
4. `safe_fetch_jobs_node`: uses the bound tool-capable Gemini model and calls the `search_jobs` tool for actual Adzuna pages; preserves prior results if a request fails.
5. `check_postings_node`: compares unique results to the target and retry limit.
6. `broaden_search_plan_node`: adds relevant title variants and increments retry count.
7. `analyze_market_node`: deterministic deduplication, employer counts, skill frequencies/co-occurrences, recency, and salary disclosure/validation.
8. `build_report_node`: Gemini produces narrative fields in a Pydantic schema; Python metrics and run notes overwrite model-generated versions before final validation.

## Reliability boundaries

- A primary and fallback Gemini model are configured separately for ordinary calls, structured output, and tool binding.
- Search failures are retained in state and reported as run issues.
- Zero postings bypass Gemini report generation and produce an `Insufficient Data` report.
- The current checkpointer is in-memory; it is suitable for a local demo but not durable production persistence.
