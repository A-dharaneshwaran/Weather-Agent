"""Gmail SMTP email delivery service with STARTTLS, retries, and keyring auth."""

from __future__ import annotations

import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

from src.config import AppConfig
from src.utils.security import get_gmail_password, redact_secrets
from src.utils.validators import validate_email


class EmailService:
    """Sends multipart HTML + plain-text emails via Gmail SMTP."""

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self.config = config or AppConfig()

    def send_email(
        self,
        sender_email: str,
        receiver_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        app_password: Optional[str] = None,
        max_retries: int = 2,
    ) -> tuple[bool, str]:
        """Send an email via Gmail SMTP STARTTLS. Only returns True after SMTP accepts."""
        if not validate_email(sender_email):
            return False, "Invalid sender email address."
        if not validate_email(receiver_email):
            return False, "Invalid receiver email address."

        password = app_password or get_gmail_password(sender_email)
        if not password:
            return False, "Gmail App Password not found in keyring."

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = sender_email
        msg["To"] = receiver_email
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        last_err = ""
        for attempt in range(max_retries + 1):
            try:
                with smtplib.SMTP(
                    self.config.smtp_host,
                    self.config.smtp_port,
                    timeout=self.config.smtp_timeout,
                ) as server:
                    server.ehlo()
                    server.starttls()
                    server.ehlo()
                    server.login(sender_email, password)
                    server.sendmail(sender_email, [receiver_email], msg.as_string())
                return True, "Email accepted by Gmail SMTP."
            except (smtplib.SMTPException, OSError) as exc:
                last_err = redact_secrets(str(exc), [password])
                if attempt < max_retries:
                    time.sleep(1.5 * (attempt + 1))

        return False, f"SMTP delivery failed: {last_err}"

    def test_connection(
        self, sender_email: str, app_password: Optional[str] = None
    ) -> tuple[bool, str]:
        """Test Gmail SMTP authentication without sending an email."""
        if not validate_email(sender_email):
            return False, "Invalid sender email address."
        password = app_password or get_gmail_password(sender_email)
        if not password:
            return False, "Gmail App Password not found in keyring."

        try:
            with smtplib.SMTP(
                self.config.smtp_host,
                self.config.smtp_port,
                timeout=self.config.smtp_timeout,
            ) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(sender_email, password)
            return True, "Gmail SMTP authentication succeeded."
        except Exception as exc:
            return False, f"Gmail SMTP test failed: {redact_secrets(str(exc), [password])}"
