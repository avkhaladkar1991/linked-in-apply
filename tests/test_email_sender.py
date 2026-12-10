
from pathlib import Path

import pytest

from app.gmail import email_sender


def test_email_sender_attaches_resume_without_real_smtp(monkeypatch, tmp_path):
    monkeypatch.setattr(email_sender, "EMAIL_SEND_ENABLED", True)

    # Create a dummy PDF inside pytest's temporary directory.
    resume_path = tmp_path / "test_resume.pdf"
    resume_bytes = b"%PDF-1.4\nFake test PDF content"
    resume_path.write_bytes(resume_bytes)

    captured = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            captured["host"] = host
            captured["port"] = port
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def ehlo(self):
            pass

        def starttls(self, context=None):
            captured["tls_context"] = context

        def login(self, username, password):
            captured["login"] = username

        def send_message(self, message):
            captured["message"] = message

    monkeypatch.setattr(email_sender, "GMAIL_ADDRESS", "test@example.com")
    monkeypatch.setattr(email_sender, "GMAIL_APP_PASSWORD", "fake-password")
    monkeypatch.setattr(email_sender.smtplib, "SMTP", FakeSMTP)

    email_sender.send_email(
        to_email="recruiter@example.com",
        subject="DevOps opportunity",
        body="Hello, please find my resume attached.",
        resume_path=str(resume_path),
    )

    message = captured["message"]

    assert captured["host"] == "smtp.gmail.com"
    assert captured["port"] == 587
    assert captured["timeout"] == 30
    assert captured["tls_context"] is not None
    assert captured["login"] == "test@example.com"

    assert message["To"] == "recruiter@example.com"
    assert message["Subject"] == "DevOps opportunity"

    attachments = list(message.iter_attachments())

    assert len(attachments) == 1
    assert attachments[0].get_filename() == "test_resume.pdf"
    assert attachments[0].get_content_type() == "application/pdf"
    assert attachments[0].get_payload(decode=True) == resume_bytes


def test_missing_gmail_credentials_prevents_smtp(monkeypatch):
    monkeypatch.setattr(email_sender, "EMAIL_SEND_ENABLED", True)

    def smtp_must_not_run(*args, **kwargs):
        pytest.fail("SMTP must not be called without Gmail credentials")

    monkeypatch.setattr(email_sender.smtplib, "SMTP", smtp_must_not_run)

    for address, password in [
        (None, "fake-password"),
        ("test@example.com", None),
    ]:
        monkeypatch.setattr(email_sender, "GMAIL_ADDRESS", address)
        monkeypatch.setattr(email_sender, "GMAIL_APP_PASSWORD", password)

        with pytest.raises(
            RuntimeError,
            match="Gmail credentials are missing",
        ):
            email_sender.send_email(
                to_email="recruiter@example.com",
                subject="Test",
                body="Test message",
            )


def test_smtp_connection_failure_is_reported(monkeypatch):
    import smtplib

    monkeypatch.setattr(email_sender, "EMAIL_SEND_ENABLED", True)
    monkeypatch.setattr(email_sender, "GMAIL_ADDRESS", "test@example.com")
    monkeypatch.setattr(email_sender, "GMAIL_APP_PASSWORD", "fake-password")

    def failing_smtp(*args, **kwargs):
        raise smtplib.SMTPConnectError(421, b"Connection failed")

    monkeypatch.setattr(email_sender.smtplib, "SMTP", failing_smtp)

    with pytest.raises(smtplib.SMTPConnectError):
        email_sender.send_email(
            to_email="recruiter@example.com",
            subject="Test",
            body="Test message",
        )


def test_smtp_authentication_failure_is_reported(monkeypatch):
    import smtplib

    monkeypatch.setattr(email_sender, "EMAIL_SEND_ENABLED", True)
    monkeypatch.setattr(email_sender, "GMAIL_ADDRESS", "test@example.com")
    monkeypatch.setattr(email_sender, "GMAIL_APP_PASSWORD", "fake-password")

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def ehlo(self):
            pass

        def starttls(self, context=None):
            pass

        def login(self, username, password):
            raise smtplib.SMTPAuthenticationError(
                535,
                b"Authentication failed",
            )

    monkeypatch.setattr(email_sender.smtplib, "SMTP", FakeSMTP)

    with pytest.raises(smtplib.SMTPAuthenticationError):
        email_sender.send_email(
            to_email="recruiter@example.com",
            subject="Test",
            body="Test message",
        )


def test_disabled_email_sending_never_connects_to_smtp(monkeypatch):
    monkeypatch.setattr(email_sender, "EMAIL_SEND_ENABLED", False)

    def smtp_must_not_run(*args, **kwargs):
        pytest.fail("SMTP must not run when email sending is disabled")

    monkeypatch.setattr(email_sender.smtplib, "SMTP", smtp_must_not_run)

    with pytest.raises(
        RuntimeError,
        match="Email sending is disabled",
    ):
        email_sender.send_email(
            to_email="recruiter@example.com",
            subject="Test",
            body="Test message",
        )
