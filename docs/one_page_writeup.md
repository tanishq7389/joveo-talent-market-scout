# Talent Market Scout Agent — Technical Write-up

## 1. Problem Statement

Recruiters need a quick, evidence-backed understanding of a talent market before opening a requisition. Manually reviewing job boards is time-consuming, while unstructured AI-generated summaries can introduce unsupported claims or overstate what limited job-posting data proves.

## 2. Solution Overview

Talent Market Scout is a human-in-the-loop AI agent that converts a hiring requirement into a structured talent-market brief.

It assesses the request, clarifies missing information when necessary, creates a search plan, retrieves real job postings through the Adzuna API, removes duplicates, computes market metrics using Python, and generates a validated report using Google Gemini and Pydantic.

The report covers job-posting volume, recent activity, leading employers, frequently mentioned skills, salary disclosures, compensation statistics, hiring outlook, and data limitations.

## 3. Agent Architecture and Workflow

The application uses LangGraph's `StateGraph` with a typed `TalentScoutState`.

The state maintains the information required across workflow steps, including:
- **Hiring request:** Role, location, seniority, work mode, and currency.
- **Clarification data:** Questions and user-provided answers.
- **Search plan:** Search terms, location, target posting count, and search metadata.
- **Retrieved postings:** Job records and retrieval information.
- **Retry metadata:** Search attempts and broadening information.
- **Analysis and report:** Computed metrics, insights, and final structured output.
- **Errors and status:** Workflow progress and error information.

The workflow follows these stages:

1. **Request assessment:** Determines whether the hiring requirement is sufficiently clear.
2. **Clarification:** Uses LangGraph's `interrupt()` to pause execution and request missing details. The workflow resumes using `Command(resume=...)` with the same thread ID.
3. **Search planning:** Generates relevant job-title search terms and search parameters.
4. **Job retrieval:** Uses a LangChain `@tool` wrapping the Adzuna API integration. Gemini is bound to the tool for search-query selection, while the application executes paginated retrieval.
5. **Search evaluation:** Deduplicates postings and checks whether enough relevant results have been collected. Conditional edges either proceed to analysis or broaden the search, subject to a configured retry limit.
6. **Market analysis:** Calculates quantitative metrics in Python.
7. **Report generation:** Produces a Pydantic-validated market brief containing structured metrics, insights, recommendations, and limitations.

An `InMemorySaver` checkpointer preserves workflow state during clarification and resumption within the running application.

## 4. Evidence Integrity and Structured Output

The system separates deterministic calculations from LLM-generated interpretation.

Python calculates posting counts, employer frequencies, skill frequencies, skill co-occurrences, recent-posting counts, and salary disclosure statistics. Duplicate job IDs are removed before analysis.

Predicted salary records are reported separately from non-predicted salary disclosures. Compensation statistics use available comparable salary records, and the report explicitly identifies inferred currency and unknown salary periods.

Gemini generates qualitative interpretations and recommendations rather than authoritative numerical metrics. Pydantic models validate internal structured outputs and the final market brief. When no postings are retrieved, the application produces an `Insufficient Data` report instead of asking the LLM to invent market evidence.

## 5. Limitations

- The current Adzuna connector records the requested date range but does not apply it as an API-side date filter.
- Retrieved postings are not reliably filtered by seniority or work mode.
- Currency may be inferred from the Adzuna country endpoint when it is missing from individual records.
- Salary periods may remain unknown.
- Compensation percentiles are calculated from reported salary-range endpoints, not one midpoint per job posting.
- Job advertisement volume does not directly measure candidate supply, applicant competition, or time-to-fill.
- Retrieved postings may not represent the complete hiring market.
- `InMemorySaver` does not preserve workflow state across application process restarts.

## 6. Future Improvements

- Introduce a durable LangGraph checkpointer for persistent workflow recovery.
- Add a human approval step for reviewing and editing the search plan.
- Expand and validate the skill taxonomy to improve role-specific skill extraction.
- Improve source-specific salary, currency, and salary-period normalization.
- Integrate additional job sources after checking their API access and usage permissions.
- Build a labelled evaluation dataset to measure retrieval relevance, report accuracy, and structured-output reliability.

## Conclusion

Talent Market Scout demonstrates an evidence-oriented, human-in-the-loop agent architecture using LangGraph, LangChain, Google Gemini, Adzuna, and Pydantic. Its primary design principle is to keep quantitative market evidence grounded in retrieved job records while using the LLM for interpretation and report generation.