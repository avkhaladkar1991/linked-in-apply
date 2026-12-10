import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

import certifi

from dotenv import load_dotenv

load_dotenv()

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
EMAIL_SEND_ENABLED = os.getenv("EMAIL_SEND_ENABLED", "false").strip().lower() == "true"

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_TIMEOUT_SECONDS = 30

_EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


def validate_email_address(email_address):
    if not isinstance(email_address, str):
        raise ValueError("Recipient must be a single email address.")

    email_address = email_address.strip()

    if (
        not email_address
        or len(email_address) > 254
        or not _EMAIL_PATTERN.fullmatch(email_address)
    ):
        raise ValueError("Invalid recipient email address.")

    return email_address


def send_email(to_email, subject, body, resume_path=None):
    if not EMAIL_SEND_ENABLED:
        raise RuntimeError("Email sending is disabled. Set EMAIL_SEND_ENABLED=true to enable it.")
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        raise RuntimeError("Gmail credentials are missing in .env")

    recipient = validate_email_address(to_email)

    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Email subject is required.")

    if "\r" in subject or "\n" in subject:
        raise ValueError("Email subject must not contain newline characters.")

    if not isinstance(body, str) or not body.strip():
        raise ValueError("Email body is required.")

    msg = EmailMessage()
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = recipient
    msg["Subject"] = subject.strip()
    msg.set_content(body)

    if resume_path:
        path = Path(resume_path)

        if not path.is_file():
            raise FileNotFoundError(f"Resume not found: {path}")

        if path.suffix.lower() != ".pdf":
            raise ValueError("Resume attachment must be a PDF file.")

        with path.open("rb") as file:
            data = file.read()

        if not data:
            raise ValueError("Resume PDF is empty.")

        msg.add_attachment(
            data,
            maintype="application",
            subtype="pdf",
            filename=path.name,
        )

    tls_context = ssl.create_default_context(cafile=certifi.where())

    with smtplib.SMTP(
        SMTP_HOST,
        SMTP_PORT,
        timeout=SMTP_TIMEOUT_SECONDS,
    ) as smtp:
        smtp.ehlo()
        smtp.starttls(context=tls_context)
        smtp.ehlo()
        smtp.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)

    print("Email successfully submitted to Gmail SMTP.")


if __name__ == "__main__":
    recipient = input("Recipient email: ").strip()
    subject = input("Subject: ").strip()
    body = input("Email body: ").strip()
    resume = input("Resume path (optional): ").strip()

    print("\n========== EMAIL PREVIEW ==========")
    print("To:", recipient)
    print("Subject:", subject)
    print("Body:", body)
    print("Attachment:", resume or "None")
    print("==================================")

    confirm = input("Send email? (yes/no): ").strip().lower()

    if confirm == "yes":
        try:
            send_email(
                recipient,
                subject,
                body,
                resume if resume else None,
            )
        except Exception as error:
            print("Email sending failed:", error)
    else:
        print("Email cancelled.")
