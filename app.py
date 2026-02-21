"""
Streamlit application for the TOPS Agentic AI Job Ecosystem.
"""

import json
import time

import streamlit as st
from agents import AgentFlow, FallbackTemplateEngine
from utils import extract_text_from_pdf, format_log_entry, send_email


def load_css() -> None:
    """Injects custom CSS from style.css into the app if available."""
    try:
        with open("style.css", "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    except FileNotFoundError:
        st.warning("style.css not found. Default Streamlit styles will be applied.")


def write_log(msg: str, status: str = "INFO") -> None:
    """Writes a formatted log message to the session state."""
    st.session_state.logs.append(format_log_entry(msg, status))


def render_logs() -> None:
    """Renders all execution logs from session state as HTML."""
    log_content = "".join([f"<p>{log}</p>" for log in st.session_state.logs])
    st.markdown(f'<div class="execution-logs">{log_content}</div>', unsafe_allow_html=True)


def main() -> None:
    """Main Streamlit execution block."""
    # pylint: disable=too-many-locals,too-many-branches,too-many-statements
    st.set_page_config(page_title="AI Job Ecosystem", page_icon="🌊", layout="wide")
    load_css()

    if "logs" not in st.session_state:
        st.session_state.logs = [
            format_log_entry("System Initialized.", "INFO"),
            format_log_entry("Awaiting user configuration and resume upload...", "INFO"),
            format_log_entry("Ready to start workflow.", "INFO")
        ]
    if "metrics" not in st.session_state:
        st.session_state.metrics = {
            "jobs_identified": 0,
            "successful_dispatches": 0,
            "api_fallbacks": 0
        }
    if "resume_parsed" not in st.session_state:
        st.session_state.resume_parsed = False
    if "parsed_data" not in st.session_state:
        st.session_state.parsed_data = {}
    if "mock_jobs" not in st.session_state:
        st.session_state.mock_jobs = []
    if "interview_prep" not in st.session_state:
        st.session_state.interview_prep = ""

    st.markdown(
        '<div class="custom-header">TOPS Agentic AI Job Ecosystem</div>',
        unsafe_allow_html=True
    )
    st.markdown(
        '<div class="sub-header">'
        'Intelligent Resume Parsing & Hyper-Personalized Outreach</div>',
        unsafe_allow_html=True
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Jobs Identified", st.session_state.metrics["jobs_identified"])
    with col2:
        st.metric("Successful Dispatches", st.session_state.metrics["successful_dispatches"])
    with col3:
        st.metric("API Fallbacks/Skips", st.session_state.metrics["api_fallbacks"])

    st.divider()

    st.sidebar.header("Agent Configuration")
    try:
        api_key = st.secrets.get("GEMINI_API_KEY", None)
    except Exception:  # pylint: disable=broad-exception-caught
        api_key = None

    if not api_key:
        api_key = st.sidebar.text_input("Gemini API Key", type="password")

    email_user = st.sidebar.text_input("SMTP Email", value="krishnamehta188@gmail.com")
    email_pass = st.sidebar.text_input("App Password", type="password")
    manual_role_input = st.sidebar.text_input("Override Role (Optional)")
    location_pref = st.sidebar.text_input("Location Preference", value="Remote")

    agent = AgentFlow(api_key=api_key)

    col_left, col_right = st.columns([1, 1])

    with col_left:
        st.markdown('<div class="glass-container">', unsafe_allow_html=True)
        st.subheader("1. Intelligent Parsing")
        uploaded_file = st.file_uploader("Upload Applicant Resume (PDF)", type=["pdf"])

        if st.button("Start Workflow") and uploaded_file and email_user and email_pass:
            st.session_state.logs = []
            st.session_state.metrics = {
                "jobs_identified": 0,
                "successful_dispatches": 0,
                "api_fallbacks": 0
            }

            write_log("Workflow Initialized.", "INFO")
            write_log("Extracting text from PDF...", "INFO")
            resume_text = extract_text_from_pdf(uploaded_file.getvalue())

            write_log("Sending to Gemini for JSON parsing...", "INFO")
            parsed_str = agent.parse_resume(resume_text)

            try:
                clean_str = parsed_str.replace('```json', '').replace('```', '').strip()
                parsed_data = json.loads(clean_str)
            except json.JSONDecodeError:
                write_log("Failed to parse Gemini response as JSON. Using fallback.", "ERROR")
                st.session_state.metrics["api_fallbacks"] += 1
                parsed_data = json.loads(FallbackTemplateEngine.get_fallback_json())

            if manual_role_input:
                parsed_data["role"] = manual_role_input
                write_log(f"Role overridden by manual input: {manual_role_input}", "INFO")

            st.session_state.parsed_data = parsed_data
            st.session_state.resume_parsed = True

            role_msg = parsed_data.get('role', 'Unknown')
            skills_msg = len(parsed_data.get('skills', []))
            write_log(f"Parsed Successfully: {role_msg} | Skills: {skills_msg}", "SUCCESS")

            write_log("Discovering mock opportunities...", "INFO")
            jobs = agent.get_mock_jobs(parsed_data.get("role"), location_pref)
            st.session_state.mock_jobs = jobs
            st.session_state.metrics["jobs_identified"] = len(jobs)
            write_log(f"Identified {len(jobs)} potential opportunities.", "SUCCESS")

            for i, job in enumerate(jobs):
                write_log(f"Processing application for {job['company']} - {job['role']}...", "INFO")

                cover_letter = agent.generate_cover_letter(
                    skills=parsed_data.get("skills", []),
                    company_name=job['company'],
                    role_applied=job['role']
                )

                if "Dear Hiring Manager" in cover_letter and len(cover_letter) < 300:
                    st.session_state.metrics["api_fallbacks"] += 1
                    write_log("Used fallback cover letter due to API limit.", "WARN")

                write_log(f"Dispatching email to {job['company']}...", "INFO")
                subject = f"Application for {job['role']} - {parsed_data.get('role', 'Candidate')}"
                success, error_msg = send_email(
                    to_email=email_user,
                    subject=subject,
                    body=cover_letter,
                    attachment_bytes=uploaded_file.getvalue(),
                    attachment_name=uploaded_file.name,
                    from_email=email_user,
                    app_password=email_pass
                )

                if success:
                    st.session_state.metrics["successful_dispatches"] += 1
                    write_log(f"Email sent successfully for {job['company']}.", "SUCCESS")
                    st.toast(f"✅ Application matched and sent to {job['company']}!")
                else:
                    write_log(f"Email failure: {error_msg}", "ERROR")
                    st.error(f"Email failed: {error_msg}")
                    if "Authentication" in error_msg:
                        st.stop()

                if i < len(jobs) - 1:
                    write_log(
                        "Applying human-mimic rate limit (20s delay) before next dispatch...",
                        "WAIT"
                    )
                    with st.spinner("Waiting 20 seconds to respect email limits..."):
                        time.sleep(20)

            write_log("Generating Interview Preparation document...", "INFO")
            prep_q = agent.generate_interview_prep(parsed_data.get("role", "Candidate"))
            st.session_state.interview_prep = prep_q
            write_log("Workflow Complete.", "SUCCESS")
            st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)

        if st.session_state.resume_parsed:
            st.markdown('<div class="glass-container">', unsafe_allow_html=True)
            st.subheader("Extracted Profile")
            st.json(st.session_state.parsed_data)
            st.markdown('</div>', unsafe_allow_html=True)

    with col_right:
        st.markdown('<div class="glass-container">', unsafe_allow_html=True)
        st.subheader("Execution Logs")
        render_logs()
        st.markdown('</div>', unsafe_allow_html=True)

        if st.session_state.interview_prep:
            st.markdown('<div class="glass-container">', unsafe_allow_html=True)
            st.subheader("Post-Process Value: Interview Prep")
            st.markdown(st.session_state.interview_prep)
            st.markdown('</div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
