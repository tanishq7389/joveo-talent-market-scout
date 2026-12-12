
import json
import uuid

import streamlit as st
from langgraph.types import Command

from src.agent.graph import graph


# =========================================================
# 1. PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Talent Market Scout",
    page_icon="🎯",
    layout="wide",
)

st.title("🎯 Talent Market Scout")
st.caption(
    "AI-powered talent market research using LangGraph, "
    "LangChain, Gemini and Adzuna."
)

st.markdown(
    """
    Enter a hiring requirement to generate an evidence-backed
    talent market brief covering job demand, employers,
    compensation, skills and hiring outlook.
    """
)


# =========================================================
# 2. SESSION STATE
# =========================================================

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if "graph_config" not in st.session_state:
    st.session_state.graph_config = {
        "configurable": {
            "thread_id": st.session_state.thread_id
        }
    }

if "awaiting_clarification" not in st.session_state:
    st.session_state.awaiting_clarification = False

if "final_result" not in st.session_state:
    st.session_state.final_result = None

if "clarification_questions" not in st.session_state:
    st.session_state.clarification_questions = []


# =========================================================
# 3. HELPER FUNCTIONS
# =========================================================

def display_final_report(result):
    """Display the generated report and provide downloads."""

    st.success("Your talent market brief is ready!")

    markdown_report = result.get("final_markdown")

    final_brief = result.get("final_brief")

    if not markdown_report or not final_brief:
        st.error("The workflow finished without a complete report.")
        st.json(result)
        return

    tab_report, tab_data = st.tabs([
        "📄 Market Brief",
        "🔍 Structured JSON",
    ])

    with tab_report:
        st.markdown(markdown_report)

        st.download_button(
            label="Download Market Brief (.md)",
            data=markdown_report,
            file_name="talent_market_brief.md",
            mime="text/markdown",
        )

    with tab_data:
        json_data = json.dumps(
            final_brief,
            indent=4,
            ensure_ascii=False,
        )

        st.json(final_brief)

        st.download_button(
            label="Download Structured Report (.json)",
            data=json_data,
            file_name="talent_market_brief.json",
            mime="application/json",
        )


def process_graph_result(result):
    """Check whether the graph paused or generated a report."""

    if "__interrupt__" in result:

        interrupt_data = result["__interrupt__"]

        if interrupt_data:
            interrupt_value = interrupt_data[0].value

            st.session_state.clarification_questions = (
                interrupt_value.get("questions", [])
            )

        st.session_state.awaiting_clarification = True
        st.session_state.final_result = None

        st.rerun()

    else:
        st.session_state.awaiting_clarification = False
        st.session_state.final_result = result
        st.rerun()


# =========================================================
# 4. NEW HIRING REQUEST FORM
# =========================================================

if not st.session_state.awaiting_clarification:

    st.subheader("1. Enter your hiring requirement")

    with st.form("hiring_request_form"):

        role = st.text_input(
            "Job role *",
            placeholder="Example: Data Analyst",
        )

        location = st.text_input(
            "Hiring location *",
            placeholder="Example: Bangalore, India",
        )

        col1, col2, col3 = st.columns(3)

        with col1:
            seniority = st.selectbox(
                "Seniority",
                [
                    "Not specified",
                    "Entry-level",
                    "Junior",
                    "Mid-level",
                    "Senior",
                    "Lead",
                    "Manager",
                ],
            )

        with col2:
            work_mode = st.selectbox(
                "Work mode",
                [
                    "Not specified",
                    "Remote",
                    "Hybrid",
                    "Onsite",
                ],
            )

        with col3:
            currency = st.selectbox(
                "Salary currency",
                ["INR", "USD", "GBP", "EUR", "CAD", "AUD", "SGD"],
            )

        submitted = st.form_submit_button(
            "🚀 Generate Talent Market Brief",
            type="primary",
            use_container_width=True,
        )

    if submitted:

        if not role.strip() or not location.strip():
            st.error("Please enter both a job role and a location.")

        else:

            # Create a fresh thread for every new request.
            st.session_state.thread_id = str(uuid.uuid4())

            st.session_state.graph_config = {
                "configurable": {
                    "thread_id": st.session_state.thread_id
                }
            }

            st.session_state.final_result = None
            st.session_state.clarification_questions = []

            initial_state = {
                "hiring_request": {
                    "role": role.strip(),
                    "location": location.strip(),
                    "seniority": (
                        None if seniority == "Not specified"
                        else seniority
                    ),
                    "work_mode": (
                        None if work_mode == "Not specified"
                        else work_mode
                    ),
                    "currency": currency,
                },
                "clarification_questions": [],
                "clarification_answers": [],
                "clarification_completed": False,
                "search_retry_count": 0,
                "errors": [],
                "status": "started",
            }

            try:
                with st.spinner(
                    "The AI agent is assessing your hiring request..."
                ):
                    result = graph.invoke(
                        initial_state,
                        config=st.session_state.graph_config,
                    )

                process_graph_result(result)

            except Exception as exc:
                st.error(f"Agent execution failed: {exc}")


# =========================================================
# 5. HUMAN-IN-THE-LOOP CLARIFICATION FORM
# =========================================================

if st.session_state.awaiting_clarification:

    st.subheader("2. Clarification required")

    st.info(
        "The AI agent needs a little more information before "
        "continuing its research. Answer the questions below."
    )

    for index, question in enumerate(
        st.session_state.clarification_questions,
        start=1,
    ):
        st.markdown(f"**{index}. {question}**")

    with st.form("clarification_form"):

        updated_role = st.text_input(
            "Confirm or update job role",
        )

        updated_location = st.text_input(
            "Confirm or update location",
        )

        updated_seniority = st.selectbox(
            "Seniority level",
            [
                "Not specified",
                "Entry-level",
                "Junior",
                "Mid-level",
                "Senior",
                "Lead",
                "Manager",
            ],
        )

        updated_work_mode = st.selectbox(
            "Work mode",
            [
                "Not specified",
                "Remote",
                "Hybrid",
                "Onsite",
            ],
        )

        updated_currency = st.selectbox(
            "Salary currency",
            ["INR", "USD", "GBP", "EUR", "CAD", "AUD", "SGD"],
        )

        clarification_submitted = st.form_submit_button(
            "Continue Research",
            type="primary",
            use_container_width=True,
        )

    if clarification_submitted:

        answers = {}

        if updated_role.strip():
            answers["role"] = updated_role.strip()

        if updated_location.strip():
            answers["location"] = updated_location.strip()

        if updated_seniority != "Not specified":
            answers["seniority"] = updated_seniority

        if updated_work_mode != "Not specified":
            answers["work_mode"] = updated_work_mode

        if updated_currency:
            answers["currency"] = updated_currency

        try:
            with st.spinner(
                "Resuming the agent from its saved checkpoint..."
            ):
                result = graph.invoke(
                    Command(resume=answers),
                    config=st.session_state.graph_config,
                )

            process_graph_result(result)

        except Exception as exc:
            st.error(f"Could not resume the agent: {exc}")


# =========================================================
# 6. FINAL REPORT
# =========================================================

if st.session_state.final_result is not None:

    st.divider()

    st.subheader("3. Generated Talent Market Brief")

    display_final_report(
        st.session_state.final_result
    )


# =========================================================
# 7. SIDEBAR
# =========================================================

with st.sidebar:

    st.header("About this project")

    st.markdown(
        """
        **Talent Market Scout Agent**

        Technologies:

        - LangGraph
        - LangChain
        - Google Gemini
        - Adzuna Jobs API
        - Pydantic
        - Streamlit

        **Capabilities**

        - Human-in-the-loop clarification
        - Real job-posting retrieval
        - Search broadening and retries
        - Market and salary analysis
        - Structured market reports
        """
    )

    st.divider()

    st.caption(
        "Built as part of the AI Enablement Engineer Fellowship "
        "technical assessment."
    )
