
import json
import re
import html
import os
from pathlib import Path

from dotenv import load_dotenv

from app.gmail.email_generator import generate_job_email
from app.gmail.email_sender import send_email


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
RESUME_DIR = PROJECT_DIR / "resume"

INPUT_FILE = DATA_DIR / "shortlisted_jobs.json"
SENT_FILE = DATA_DIR / "sent_emails.json"

MAX_EMAILS_PER_RUN = 5
MIN_MATCH_PERCENTAGE = 30

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


def load_json(path, default):
    if not path.exists():
        return default

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_resume():
    resumes = sorted(RESUME_DIR.glob("*.pdf"))

    if not resumes:
        print("No PDF resume found in resume folder.")
        return None

    if len(resumes) > 1:
        print("Multiple resumes found. Using:", resumes[0].name)

    return resumes[0]


def extract_emails(job):
    # Search only actual post content, not URLs or search metadata.
    content = " ".join([
        str(job.get("title", "")),
        str(job.get("description", ""))
    ])

    content = html.unescape(
        re.sub(r"<[^>]+>", " ", content)
    )

    return sorted(set(EMAIL_PATTERN.findall(content)))


def parse_email(generated_text):
    subject = ""
    body_lines = []
    body_started = False

    for line in generated_text.splitlines():
        stripped = line.strip()

        if stripped.upper().startswith("SUBJECT:"):
            subject = stripped.split(":", 1)[1].strip()

        elif stripped.upper() == "BODY:":
            body_started = True

        elif body_started:
            body_lines.append(line)

    body = "\n".join(body_lines).strip()

    if not subject or not body:
        return None, None

    return subject, body


def main():
    load_dotenv(PROJECT_DIR / ".env")

    print("\nAI JOB OUTREACH AGENT")
    print("=" * 45)

    if os.getenv("EMAIL_SEND_ENABLED", "").lower() != "true":
        print("Automatic email sending is disabled.")
        print("Set EMAIL_SEND_ENABLED=true in your .env file.")
        return

    jobs = load_json(INPUT_FILE, [])
    sent_records = load_json(SENT_FILE, [])

    if not jobs:
        print("No shortlisted jobs found.")
        return

    resume_path = get_resume()

    if not resume_path:
        return

    candidate_profile = """
    DevOps Engineer with 8+ years of experience.

    Skills:
    GCP, AWS, Kubernetes, Terraform, Jenkins, Ansible,
    Linux, Docker, Helm, CI/CD and infrastructure automation.

    Experience with AI-assisted incident troubleshooting,
    Python, LLMs and RAG-based projects.
    """

    sent_keys = {
        (record.get("email", "").lower(), record.get("job_link", ""))
        for record in sent_records
    }

    sent_this_run = 0

    print(f"\nJobs discovered: {len(jobs)}")
    print(f"Sending limit: {MAX_EMAILS_PER_RUN}")
    print("\nStarting automated outreach...\n")

    for job in jobs:

        if sent_this_run >= MAX_EMAILS_PER_RUN:
            print("Per-run sending limit reached.")
            break

        title = job.get("title", "Unknown job")
        description = job.get("description", "")
        job_link = job.get("link", "")
        match_percentage = job.get("match_percentage", 0)

        if match_percentage < MIN_MATCH_PERCENTAGE:
            print(f"Skipping low-match job: {title[:80]}")
            continue

        emails = extract_emails(job)

        if not emails:
            print(f"No recruiter email found: {title[:80]}")
            continue

        job_description = f"""
        Job Title:
        {title}

        Job Description:
        {description}

        Original Job Link:
        {job_link}
        """

        for recruiter_email in emails:

            if sent_this_run >= MAX_EMAILS_PER_RUN:
                break

            key = (recruiter_email.lower(), job_link)

            if key in sent_keys:
                print(f"Already contacted: {recruiter_email}")
                continue

            print(f"\nGenerating email for: {recruiter_email}")
            print(f"Job: {title[:100]}")

            try:
                generated_email = generate_job_email(
                    job_description=job_description,
                    recruiter_email=recruiter_email,
                    candidate_profile=candidate_profile
                )

                subject, body = parse_email(generated_email)

                if not subject or not body:
                    print("Email generation failed. Skipping.")
                    continue

                body = body.replace(
                    "[Recruiter's Name]", "Hiring Team"
                )
                body = body.replace("[Company Name]", "your company")
                body = body.replace("[Your Name]", "Akshay")
                body = body.replace(
                    "[Your Contact Information]", ""
                )

                print(f"Sending email to {recruiter_email}...")

                send_email(
                    to_email=recruiter_email,
                    subject=subject,
                    body=body,
                    resume_path=str(resume_path)
                )

                # Record only after the sender returns successfully.
                record = {
                    "email": recruiter_email,
                    "job_title": title,
                    "job_link": job_link,
                    "subject": subject,
                    "status": "sent"
                }

                sent_records.append(record)
                save_json(SENT_FILE, sent_records)

                sent_keys.add(key)
                sent_this_run += 1

                print("Email sent successfully.")

            except Exception as error:
                print(f"Failed to send to {recruiter_email}: {error}")

    print("\n" + "=" * 45)
    print("OUTREACH SUMMARY")
    print("=" * 45)
    print(f"Emails sent this run: {sent_this_run}")
    print(f"Total recorded sends: {len(sent_records)}")
    print(f"History: {SENT_FILE}")


if __name__ == "__main__":
    main()
