# Talent Market Scout Agent — Technical Write-up

## Problem

Recruiters often need a quick, evidence-backed view of a role and location before opening a requisition. Manually checking job boards is time-consuming, and unstructured summaries can overstate what a small sample actually proves.

## Solution

Talent Market Scout is a human-in-the-loop agent that converts a hiring request into a structured talent-market brief. It clarifies ambiguous requests, plans relevant title searches, retrieves real postings through Adzuna, deduplicates results, computes market metrics in Python, and uses Gemini to produce a validated narrative report.

## Agent design

The workflow is implemented as a LangGraph `StateGraph` with a typed `TalentScoutState`. Request assessment routes clear requests directly to search planning and unclear requests to a clarification node. The clarification node uses `interrupt()` and resumes with `Command(resume=...)` under the same thread ID and an `InMemorySaver` checkpointer. Conditional routing checks the number of unique postings and either proceeds to analysis or broadens the search, with a configured retry limit.

The Adzuna integration is exposed as a LangChain `@tool`. Gemini is tool-bound for query selection; the application executes the tool for paginated retrieval. Pydantic validates both internal structured outputs and the final market brief.

## Evidence integrity

Counts, employer frequencies, skill frequencies, skill co-occurrences, recent-posting counts, and salary disclosure metrics are computed in Python. The LLM supplies interpretation, not authoritative counts. Duplicate IDs are removed. Predicted salaries are separated from non-predicted disclosures. Compensation statistics are withheld when records cannot be compared reliably. A zero-posting run returns an `Insufficient Data` report without asking Gemini to invent market evidence.

## Limitations

The current connector does not apply the planned date range as an API-side filter and does not reliably filter all postings by seniority or work mode. Currency may be inferred from the Adzuna country endpoint when not supplied on a record. Salary period is unknown, and percentiles are calculated from reported range endpoints rather than one midpoint per job. Job advertisements do not measure candidate supply, applicant competition, or time-to-fill. `InMemorySaver` does not persist across process restarts.

## Next production improvements

Use a durable LangGraph checkpointer, add a human approval step for search plans, expand and validate the skill taxonomy, introduce source-specific salary period/currency normalization, add additional job sources with permission checks, and evaluate relevance and report quality against a labelled test set.
