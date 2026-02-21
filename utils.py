"""
Utility functions for PDF parsing, email dispatch, and formatting logs.
"""

import io
import smtplib
from datetime import datetime
from email.message import EmailMessage

# pyre-ignore[21]
from pypdf import PdfReader


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extracts text from a given PDF file bytes."""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        extracted_texts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                extracted_texts.append(str(page_text))
        return "\n".join(extracted_texts).strip()
    except Exception as exc:  # pylint: disable=broad-exception-caught
        return f"Error extracting text from PDF: {str(exc)}"


def send_email(
    to_email: str,
    subject: str,
    body: str,
    attachment_bytes: bytes,
    attachment_name: str,
    from_email: str,
    app_password: str
) -> tuple[bool, str]:
    """Sends an email with an optional PDF attachment via Gmail SMTP."""
    # pylint: disable=too-many-arguments,too-many-positional-arguments
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = from_email
    msg['To'] = to_email
    msg.set_content(body)

    if attachment_bytes and attachment_name:
        msg.add_attachment(
            attachment_bytes,
            maintype='application',
            subtype='pdf',
            filename=attachment_name
        )

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(from_email, app_password)
            smtp.send_message(msg)
        return True, "Email sent successfully."
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP Authentication Error: Please check your App Password and Email."
    except Exception as exc:  # pylint: disable=broad-exception-caught
        return False, f"Email sending failed: {str(exc)}"


def format_log_entry(message: str, status: str = "INFO") -> str:
    """Formats a message for the execution logs."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    return f"[{timestamp}] [{status}] {message}"
