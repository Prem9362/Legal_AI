"""Small stdio MCP server that sends a user-approved issue-review email."""

import os
import smtplib
import re
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv
from mcp.server import MCPServer


BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

mcp = MCPServer("Legal AI Assistant email")


@mcp.tool()
def send_issue_report(recipient: str, subject: str, report: str) -> str:
    """Send the issue-review report to the email address selected by the user."""
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", recipient):
        raise ValueError("Enter a valid recipient email address.")
    if not subject.strip() or not report.strip():
        raise ValueError("The email subject and report cannot be empty.")
    host = os.getenv("SMTP_HOST")
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    sender = os.getenv("SMTP_FROM_EMAIL") or username
    port = int(os.getenv("SMTP_PORT", "587"))
    use_ssl = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
    use_starttls = os.getenv("SMTP_USE_STARTTLS", "true").lower() == "true"

    if not all((host, username, password, sender)):
        raise ValueError(
            "Email is not configured. Add SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, "
            "and SMTP_FROM_EMAIL to backend/.env."
        )

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(report)

    if use_ssl:
        with smtplib.SMTP_SSL(host, port, timeout=30) as smtp:
            smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=30) as smtp:
            smtp.ehlo()
            if use_starttls:
                smtp.starttls()
                smtp.ehlo()
            smtp.login(username, password)
            smtp.send_message(message)

    return "Issue review email sent successfully."


if __name__ == "__main__":
    mcp.run(transport="stdio")
