# Talent Market Scout Agent

An evidence-backed, human-in-the-loop talent market research agent built with **LangGraph, LangChain, Google Gemini, Adzuna, Pydantic, and Streamlit**.

The application turns a recruiter’s hiring request into a structured market brief covering retrieved job-posting volume, employers, skill mentions, salary disclosure, comparable compensation (when possible), and an explicitly qualified hiring outlook.

## What it does

1. Accepts a role, location, seniority, work mode, and preferred display currency.
2. Uses Gemini to assess whether the request is clear.
3. Pauses the LangGraph workflow with `interrupt()` when clarification is needed.
4. Resumes the same graph thread with `Command(resume=...)` and an in-memory checkpointer.
5. Creates a search plan with related title variants.
6. Uses a LangChain `@tool` (`search_jobs`) to access real Adzuna job postings.
7. Retrieves pages, deduplicates by posting ID, and broadens the search up to the configured retry limit.
8. Calculates market metrics deterministically in Python.
9. Uses Pydantic structured output for the narrative brief, while retaining Python-calculated metrics as authoritative.
10. Produces Markdown and JSON downloads in Streamlit.

## Architecture

```text
Recruiter request
      |
      v
Assess request (Gemini structured output)
      |
      +---- clear -------------------------------+
      |                                          |
      +---- unclear --> interrupt()              |
                         |                       |
                    Recruiter answers             |
                         |                       |
                    Command(resume)               |
                         +-----------------------+
      |
      v
Create search plan
      |
      v
Fetch jobs (Gemini tool binding + Adzuna @tool)
      |
      v
Deduplicate + check target
      |
      +---- target reached / retry limit --------+
      |                                          |
      +---- not enough --> broaden plan --> fetch+
      |
      v
Deterministic market analysis (Python)
      |
      v
Pydantic-validated narrative report (Gemini)
      |
      v
Markdown + JSON in Streamlit
```

### Main folders

| Path | Purpose |
|---|---|
| `app.py` | Streamlit user interface |
| `src/agent/state.py` | Typed LangGraph state |
| `src/agent/graph.py` | StateGraph, checkpointer, conditional routing |
| `src/agent/nodes.py` | Workflow nodes, interrupts, retrieval, report assembly |
| `src/agent/llm.py` | Gemini primary/fallback model configuration |
| `src/agent/prompts.py` | Clarification, planning, analysis, and report prompts |
| `src/api/adzuna.py` | Adzuna API client and job normalization |
| `src/api/tools.py` | LangChain `@tool` wrapper |
| `src/analysis/market_analyzer.py` | Deterministic metrics and salary validation |
| `src/models/schemas.py` | Pydantic report schemas |
| `tests/` | Focused unit and workflow tests |
| `samples/` | Example run summaries |

## Requirements

- Python 3.11 or 3.12 (the project was developed with Python 3.12.2).
- VS Code or another Python editor.
- A Google AI Studio API key for Gemini.
- Adzuna developer API credentials.
- Internet access for model and job API calls.

Free-tier availability, quotas, model names, and provider terms can change. The project does not guarantee unlimited free API usage or commercial/redistribution rights. Check the current Google and Adzuna terms before using real or sensitive hiring data.

## Setup (Windows PowerShell)

### 1. Create and activate a virtual environment

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation for the current session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure API credentials

Copy the template:

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace the placeholders with your own Google AI Studio and Adzuna credentials.

**Never commit `.env`, paste keys into source code, or upload it to GitHub.** The `.gitignore` excludes it. The `GEMINI_MODEL` and `FALLBACK_GEMINI_MODEL` values can be changed in `.env` if provider model availability changes.

`ADZUNA_COUNTRY` is the fallback market when the location does not explicitly identify a supported country. For international requests, include the country in the location, e.g. `Austin, Texas, USA` or `Bangalore, India`.

### 4. Run the application

From the project root:

```powershell
streamlit run app.py
```

Streamlit prints a local URL, normally `http://localhost:8501`.

## Run tests

Run these from the project root with the virtual environment active:

```powershell
python -m tests.test_graph
python -m tests.test_gemini_fallback
python -m tests.test_market_analyzer
python -m tests.test_market_analyzer_evidence
python -m tests.test_zero_postings
python -m tests.test_interrupt_resume
```

`test_gemini_fallback` makes a live Gemini request. It may consume quota or fail temporarily due to provider availability. The other tests are designed to validate local graph, analysis, and workflow behavior.

The project archive supplied for review had the following five tests passing on the developer's machine: Gemini connection, market analysis, evidence validation, zero-posting safeguard, and interrupt/resume. The graph compilation test is included in the consolidated command above.

## Important interpretation and data limitations

- **Sample, not census:** The report describes the retrieved Adzuna sample, not every open job in the market.
- **Search target:** The target is a retrieval target, not a guarantee that the API can supply that many relevant unique postings.
- **Date range:** The plan records a recent-posting window, but the current Adzuna connector does not apply it as an API-side date filter. The report counts recent postings separately using returned posting dates.
- **Seniority and work mode:** These are captured in the request and clarification flow, but the current Adzuna query does not reliably filter every result by them. Treat the retrieved sample as requiring human relevance review.
- **Country detection:** The connector detects several country names/codes in the supplied location. If no supported country is explicit, it falls back to `ADZUNA_COUNTRY`; include the country to avoid searching the wrong market.
- **Salary currency:** If Adzuna does not return a currency field, the connector uses a country-endpoint currency fallback and records the provenance. This is an inference from the selected Adzuna market, not an employer-provided currency field.
- **Salary prediction:** Predicted salaries are separated from non-predicted salary records.
- **Salary period:** The connector does not establish whether a salary is hourly, monthly, or annual, so the period remains `unknown`.
- **Compensation percentiles:** The current calculation uses reported minimum and maximum salary endpoints as observations. It does not calculate one midpoint per job or represent accepted offers. Interpret the resulting percentiles cautiously.
- **Disclosure vs. usable compensation:** A posting can disclose a salary but still be unusable for comparable compensation because its currency or values are missing/invalid.
- **Skills:** Skills are extracted from title and description using a finite keyword/alias dictionary. This can miss synonyms and context; it is not a full semantic skill taxonomy.
- **Hiring outlook:** Job ads measure observed employer demand, not candidate supply, applicant competition, or time-to-fill. The outlook is explicitly indicative.
- **Checkpointing:** `InMemorySaver` supports pause/resume during the running application process. It is not durable across a process restart or redeployment.
- **API terms and quotas:** Google and Adzuna free-tier quotas, permitted use, and availability can change. Do not send confidential personal or candidate data to public model/API services without authorization.

## Example runs

See:
- `samples/data_analyst_bangalore_run.md`
- `samples/software_engineer_austin_run.md`

These are summaries of development runs, not claims that the sample covers the entire market.

## Security and GitHub checklist

Before pushing:

- Confirm `.env` is not staged: `git status --short`.
- Confirm no API keys appear in tracked files.
- Keep `.env.example` as placeholders only.
- Do not upload `venv/`, `.git/`, `__pycache__/`, or local logs.
- Review sample reports for personal or confidential information.

Suggested first commit sequence:

```powershell
git init
git add .
git status
git commit -m "Build LangGraph talent market scout agent"
```

Create a public GitHub repository, add it as `origin`, and push your default branch. Do not publish API credentials or private employer data.

## Deployment note

The application can be run locally at no hosting cost. Streamlit Community Cloud may offer a free deployment option subject to current availability and resource limits. For deployment, add API keys as platform secrets rather than committing `.env`. Remember that an in-memory LangGraph checkpointer will not preserve an interrupted thread after a process restart.

## Assessment-focused design choices

- LangGraph `StateGraph` and a typed `TalentScoutState` make workflow state explicit.
- `interrupt()` and `Command(resume=...)` implement human-in-the-loop clarification.
- `InMemorySaver` checkpoints the same thread during a live session.
- Conditional routing decides whether to clarify and whether to broaden a search.
- `search_jobs` is a LangChain tool backed by Adzuna.
- Pydantic models validate structured market briefs.
- Python computes counts and salary metrics deterministically; the LLM is used for request assessment, search planning, tool selection, and narrative interpretation.
- Zero retrieved postings trigger a deterministic insufficient-data report instead of asking the LLM to invent findings.
