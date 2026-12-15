
import os
from pathlib import Path

from dotenv import load_dotenv
from app.gmail.email_sender import send_email

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

recipient = os.getenv("TEST_RECIPIENT_EMAIL")
resume_dir = PROJECT_DIR / "resume"
resumes = list(resume_dir.glob("*.pdf"))

if os.getenv("EMAIL_SEND_ENABLED", "").lower() != "true":
    raise SystemExit("Email sending is disabled in .env")

if not recipient:
    raise SystemExit("TEST_RECIPIENT_EMAIL is missing in .env")

if not resumes:
    raise SystemExit("No PDF resume found in resume folder")

resume = resumes[0]

send_email(
    to_email=recipient,
    subject="AI Job Outreach Agent - Test Email",
    body=(
        "Hello,\n\n"
        "This is a test email from my AI Job Outreach Agent.\n"
        "The Gmail SMTP integration and resume attachment "
        "are being tested.\n\n"
        "Regards,\n"
        "Akshay"
    ),
    resume_path=str(resume)
)

print("Test email sent successfully.")
print(f"Recipient: {recipient}")
print(f"Attachment: {resume.name}")
