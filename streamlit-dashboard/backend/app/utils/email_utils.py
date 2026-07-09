"""
email_utils.py
==============
SMTP wrapper for sending PDF reports and HTML alerts.
Uses environment variables for configuration.
"""
from __future__ import annotations

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import logging

log = logging.getLogger("lumen.email")

# Configuration (Placeholders)
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "notifications@lumen.io")
SMTP_PASS = os.environ.get("SMTP_PASS", "")
FROM_EMAIL = os.environ.get("FROM_EMAIL", "Lumen Analytics <notifications@lumen.io>")

def send_email(
    to_email: str,
    subject: str,
    body_html: str,
    attachment_path: str | None = None,
    attachment_name: str | None = None
) -> bool:
    """Send an HTML email with an optional attachment."""
    if not SMTP_PASS:
        log.warning("SMTP_PASS not set. Email send skipped (Simulation mode).")
        log.info(f"EMAIL SIMULATION: To: {to_email}, Subject: {subject}")
        return True

    try:
        msg = MIMEMultipart()
        msg["From"] = FROM_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject

        msg.attach(MIMEText(body_html, "html"))

        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=attachment_name or os.path.basename(attachment_path))
            part['Content-Disposition'] = f'attachment; filename="{attachment_name or os.path.basename(attachment_path)}"'
            msg.attach(part)

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
        
        log.info(f"Email sent successfully to {to_email}")
        return True
    except Exception as e:
        log.error(f"Failed to send email to {to_email}: {e}")
        return False
