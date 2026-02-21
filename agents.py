"""
Agent classes for executing LLM workflows including formatting and JSON extraction.
"""

import functools
import json
import time

import google.generativeai as genai


def retry_on_exception(retries=3, delay=5, backoff=2, exceptions=(Exception,)):
    """Retry decorator with exponential backoff for quota/rate limits."""
    def decorator_retry(func):
        @functools.wraps(func)
        def wrapper_retry(*args, **kwargs):
            m_retries, m_delay = retries, delay
            while m_retries > 1:
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:  # pylint: disable=broad-exception-caught
                    # Check if it's a 429 quota/rate limit error
                    if "429" in str(exc) or "quota" in str(exc).lower():
                        time.sleep(m_delay)
                        m_retries -= 1
                        m_delay *= backoff
                    else:
                        raise exc
            return func(*args, **kwargs)
        return wrapper_retry
    return decorator_retry


class FallbackTemplateEngine:
    """Provides fallback static templates when API fails."""

    @staticmethod
    def get_fallback_json() -> str:
        """Returns fallback JSON for candidate data."""
        return json.dumps({
            "role": "General Software Engineer",
            "skills": ["Python", "General Engineering"],
            "experience_level": "Mid-Level"
        })

    @staticmethod
    def get_fallback_cover_letter(company: str) -> str:
        """Returns fallback cover letter."""
        return (
            f"Dear Hiring Manager at {company},\n\nI am writing to express my interest "
            "in the available position. I believe my skills match the requirements.\n\n"
            "Sincerely,\nCandidate"
        )

    @staticmethod
    def get_fallback_interview_questions() -> str:
        """Returns fallback interview questions."""
        return (
            "1. Tell me about yourself.\n"
            "2. What are your strengths and weaknesses?\n"
            "3. Describe a time you overcame a technical challenge."
        )


class AgentFlow:
    """Wrapper class for Google Generative AI routines."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        if self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel(
                'gemini-1.5-flash',
                generation_config={"response_mime_type": "application/json"}
            )
            self.text_model = genai.GenerativeModel('gemini-1.5-flash')
        else:
            self.model = None
            self.text_model = None

    @retry_on_exception(retries=3, delay=5)
    def parse_resume(self, text: str) -> str:
        """Parses a resume using the LLM and returns structured JSON string."""
        if not self.model:
            return FallbackTemplateEngine.get_fallback_json()

        prompt = (
            "Analyze the following resume text and extract the candidate's primary job role, "
            "their key technical/soft skills, and their estimated experience level.\n"
            "Return the exact JSON structure:\n"
            "{\n"
            '    "role": "string",\n'
            '    "skills": ["skill1", "skill2"],\n'
            '    "experience_level": "string"\n'
            "}\n\n"
            f"Resume text:\n{text}"
        )
        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as exc:  # pylint: disable=broad-exception-caught
            print(f"Agent API Error: {exc}")
            return FallbackTemplateEngine.get_fallback_json()

    @retry_on_exception(retries=3, delay=5)
    def generate_cover_letter(self, skills, company_name: str, role_applied: str) -> str:
        """Generates a tailored cover letter given candidate skills and target company."""
        if not self.text_model:
            return FallbackTemplateEngine.get_fallback_cover_letter(company_name)

        skills_str = ", ".join(skills) if isinstance(skills, list) else skills
        prompt = (
            f"Write a professional, compelling cover letter (around 3 paragraphs) for the "
            f"position of {role_applied} at {company_name}.\n"
            f"The candidate has the following skills: {skills_str}.\n"
            f"Focus on how these skills make the candidate a great fit for {company_name}.\n"
            'Do not include placeholder brackets like [Your Name] at the bottom, just sign '
            'it as "The Candidate".'
        )
        try:
            response = self.text_model.generate_content(prompt)
            return response.text
        except Exception as exc:  # pylint: disable=broad-exception-caught
            print(f"Agent API Error: {exc}")
            return FallbackTemplateEngine.get_fallback_cover_letter(company_name)

    @retry_on_exception(retries=3, delay=5)
    def generate_interview_prep(self, role: str) -> str:
        """Generates interview questions to prepare the candidate."""
        if not self.text_model:
            return FallbackTemplateEngine.get_fallback_interview_questions()

        prompt = (
            f"Generate exactly 10 highly relevant, challenging technical and behavioral "
            f"interview preparation questions for a {role} position.\n"
            "Format them as a numbered list."
        )
        try:
            response = self.text_model.generate_content(prompt)
            return response.text
        except Exception as exc:  # pylint: disable=broad-exception-caught
            print(f"Agent API Error: {exc}")
            return FallbackTemplateEngine.get_fallback_interview_questions()

    def get_mock_jobs(self, role: str, location: str = "Remote") -> list:
        """Simulated Job Discovery returning mock opportunities."""
        base_role = role if role and role.strip() else "Software Engineer"
        jobs = [
            {"company": "TechInnovate Inc.", "role": f"Senior {base_role}", "location": location},
            {"company": "Global Solutions LLC", "role": f"{base_role}", "location": location},
            {"company": "NextGen Startups", "role": f"Lead {base_role}", "location": location}
        ]
        return jobs
