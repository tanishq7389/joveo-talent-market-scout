# 🎯 Talent Market Scout Agent

**An AI-powered, human-in-the-loop talent market research agent built with LangGraph, LangChain, Google Gemini, Adzuna, Pydantic, and Streamlit.**

Talent Market Scout converts hiring requirements into evidence-backed talent market briefs. It retrieves real job postings, analyzes employer activity, skill demand and salary disclosures, and generates structured market reports.

Built as part of the **AI Enablement Engineer Fellowship technical assessment**.

---

## 🚀 Live Application

**Streamlit App:** https://joveo-talent-market-scout-j9ftqtbdwke63dwdsdxppk.streamlit.app/

**GitHub Repository:** https://github.com/tanishq7389/joveo-talent-market-scout

---

## ✨ Key Features

- **Human-in-the-loop clarification:** Identifies incomplete hiring requirements and pauses to collect missing information.
- **Workflow resumption:** Uses LangGraph `interrupt()` and `Command(resume=...)` to continue the same workflow after clarification.
- **Real job-posting retrieval:** Fetches job listings through the Adzuna Jobs API.
- **LLM-powered search planning:** Uses Google Gemini to select relevant search queries.
- **Search broadening and retries:** Broadens searches when the initial retrieval does not return enough postings, subject to a configured retry limit.
- **Duplicate removal:** Deduplicates retrieved job postings before analysis.
- **Market analysis:** Calculates employer distribution, skill frequencies, recent activity and salary disclosure statistics.
- **Compensation analysis:** Calculates salary statistics from usable salary records and reports currency and salary-period limitations.
- **Structured reports:** Uses Pydantic models to validate the generated market brief.
- **Interactive interface:** Provides a Streamlit interface for entering requirements, answering clarification questions, and viewing reports.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application and analysis |
| LangGraph | Agent workflow, state management and conditional routing |
| LangChain | LLM integration and tool calling |
| Google Gemini | Search planning, structured outputs and report interpretation |
| Adzuna Jobs API | Real job-posting retrieval |
| Pydantic | Structured data validation |
| Streamlit | Web application interface |
| Pandas | Data processing and analysis |
| Plotly | Data visualization |
| python-dotenv | Environment configuration |

---

## 🏗️ Architecture

```mermaid
flowchart TD
    A[Hiring Requirement] --> B[Request Assessment]
    B --> C{Sufficient Information?}
    C -->|No| D[Clarification Interrupt]
    D --> E[User Provides Answers]
    E --> F[Resume Using Same Thread]
    F --> G[Search Planning]
    C -->|Yes| G
    G --> H[Gemini Tool Calling]
    H --> I[Adzuna Jobs API]
    I --> J[Retrieve and Deduplicate]
    J --> K{Enough Postings?}
    K -->|No| L[Broaden Search and Retry]
    L --> I
    K -->|Yes| M[Python Market Analysis]
    M --> N[Pydantic Validation]
    N --> O[Structured Market Brief]
    O --> P[Streamlit Results]
```

### Workflow overview

1. The user submits a hiring requirement, including role and location.
2. The agent assesses whether the request contains sufficient information.
3. If clarification is needed, LangGraph pauses execution and collects answers from the user.
4. The workflow resumes using the same thread ID and stored checkpoint state.
5. Gemini helps create relevant search queries.
6. The LangChain job-search tool retrieves postings from Adzuna.
7. Retrieved postings are deduplicated and evaluated against the target posting count.
8. If necessary, the search is broadened within the configured retry limit.
9. Python computes quantitative market metrics.
10. Gemini generates qualitative insights and recommendations, with Pydantic validating structured outputs.
11. The final report is displayed in Streamlit.

---

## 📊 Market Brief Contents

The generated report includes:

- Executive summary
- Market snapshot
- Recent posting activity
- Top hiring employers
- Employer distribution
- Most requested skills
- Frequently co-occurring skills
- Salary disclosure statistics
- Compensation analysis
- Market insights and confidence explanations
- Hiring recommendations
- Indicative hiring outlook
- Run notes and search coverage
- Assumptions and limitations
- Structured JSON output

---

## 📁 Project Structure

```text
talent-market-scout/
│
├── app.py
├── main.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
│
├── src/
│   ├── agent/
│   │   ├── graph.py
│   │   ├── nodes.py
│   │   ├── state.py
│   │   └── llm.py
│   │
│   ├── api/
│   │   ├── adzuna.py
│   │   └── tools.py
│   │
│   ├── analysis/
│   │   └── market_analyzer.py
│   │
│   ├── models/
│   │   └── schemas.py
│   │
│   ├── memory/
│   └── utils/
│
├── samples/
│
├── reports/
│
├── docs/
│   └── technical_writeup.md
│
└── tests/
```

---

## ⚙️ Setup and Installation

### Prerequisites

- Python 3.12 or compatible version
- Git
- Google Gemini API key
- Adzuna API application ID and key

### 1. Clone the repository

```bash
git clone https://github.com/tanishq7389/joveo-talent-market-scout.git
cd joveo-talent-market-scout
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root using `.env.example` as a template.

```env
GOOGLE_API_KEY=your_google_gemini_api_key

GEMINI_MODEL=gemini-3.5-flash-lite
FALLBACK_GEMINI_MODEL=gemini-3.1-flash-lite

ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_APP_KEY=your_adzuna_app_key
ADZUNA_COUNTRY=in

TARGET_POSTINGS=100
MIN_POSTINGS=20
MAX_SEARCH_RETRIES=2
```

Replace the placeholder values with your own API credentials.

**Important:** Never commit `.env` or expose API credentials in public repositories, screenshots, or demonstration videos. The `.env` file is excluded through `.gitignore`.

API access and free-tier limits are subject to the providers' current terms.

---

## ▶️ Running the Application

Start the Streamlit application:

```bash
streamlit run app.py
```

Open the local URL displayed in the terminal, usually:

```text
http://localhost:8501
```

### Using the application

1. Enter a job role and hiring location.
2. Select seniority, work mode and salary currency if applicable.
3. Submit the hiring requirement.
4. Answer clarification questions if the agent requests more information.
5. Allow the agent to retrieve and analyze job postings.
6. Review the generated market brief and structured JSON.

---

## 🧪 Running Tests

Run the test modules from the project root:

```bash
python -m tests.test_graph
python -m tests.test_gemini_fallback
python -m tests.test_market_analyzer
python -m tests.test_market_analyzer_evidence
python -m tests.test_zero_postings
python -m tests.test_interrupt_resume
python -m tests.test_adzuna_normalization
```

These tests cover:

- Graph compilation and workflow nodes
- Gemini model-chain integration
- Market metric calculations
- Skill and salary evidence handling
- Zero-posting safeguards
- Human-in-the-loop interruption and resumption
- Adzuna country and salary normalization

---

## 🔐 Configuration and Deployment

The application supports local environment variables and Streamlit Cloud secrets.

For Streamlit Community Cloud, configure the required API credentials and application settings in the app's Secrets settings using TOML key-value entries.

Do not add credentials to source files or commit them to GitHub.

---

## ⚠️ Assumptions and Limitations

- Adzuna retrieval results represent a sample of available job advertisements, not a complete market census.
- The current connector records the requested date range but does not apply it as an API-side date filter.
- Seniority and work-mode filtering are not guaranteed across all retrieved postings.
- Currency may be inferred from the selected Adzuna country endpoint if an individual record does not provide it.
- Salary period may remain unknown.
- Compensation percentiles are calculated using reported salary-range endpoints rather than one midpoint per job.
- Predicted salary records are separated from non-predicted salary disclosures.
- Job-posting volume does not directly measure candidate supply, applicant competition or time-to-fill.
- The current `InMemorySaver` checkpointer does not persist workflow state across application restarts.

---

## 🔮 Future Improvements

- Persistent LangGraph checkpoint storage.
- Human approval and editing of search plans.
- Improved role-specific skill extraction and taxonomy.
- More robust salary currency and period normalization.
- Additional job-board integrations with appropriate API permissions.
- Better retrieval relevance evaluation and automated report-quality testing.
- Historical market comparisons and trend analysis.

---

## 👨‍💻 Author

**Tanishq Jain**

AI/ML Engineering | Python | LangChain | LangGraph | NLP | Generative AI

---

*Developed as part of the AI Enablement Engineer Fellowship technical assessment.*