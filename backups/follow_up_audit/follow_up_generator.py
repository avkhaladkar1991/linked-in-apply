import json
from pathlib import Path
from datetime import date, datetime

from app.llm.ollama_client import generate_response

TRACKER_FILE = Path("data/outreach_tracker.json")
APPROVED_FILE = Path("data/approved_outreach.json")
FOLLOW_UP_DRAFTS_FILE = Path("data/follow_up_drafts.json")


def load_json(path, default=None):
    if default is None:
        default = []

    if not path.exists():
        return default

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        print(f"Warning: Unable to read {path}")
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def normalize_list(data):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("jobs", "records", "entries"):
            if isinstance(data.get(key), list):
                return data[key]

    return []


def find_due_jobs(tracker):

    today = date.today()
    due_jobs = []

    for job in tracker:

        follow_up_date = job.get("follow_up_date", "")
        reply_status = job.get("reply_status", "")
        follow_up_status = job.get("follow_up_status", "")

        if not follow_up_date:
            continue

        if reply_status == "Reply received":
            continue

        if follow_up_status in (
            "Completed",
             "Sent",
            "Cancelled - reply received"
        ):
            continue

        if job.get("outreach_status") != "Email sent":
            continue

        try:
            due_date = datetime.strptime(
                follow_up_date, "%Y-%m-%d"
            ).date()
        except ValueError:
            continue

        if due_date <= today:
            due_jobs.append(job)

    return due_jobs


def find_original_job(approved_jobs, job_link):

    for job in approved_jobs:

        original_link = (
            job.get("job_link")
            or job.get("job_url")
            or job.get("link")
            or ""
        )

        if original_link == job_link:
            return job

    return None


def extract_original_draft(job):

    for key in (
        "draft",
        "email_draft",
        "outreach_draft",
        "message",
        "body",
    ):
        value = job.get(key)

        if isinstance(value, str) and value.strip():
            return value

    return ""


def generate_follow_up_email(job, contact, original_draft):

    job_title = job.get("job_title", "the opportunity")
    company = job.get("company", "the company")
    recruiter_name = contact.get("name", "")
    recruiter_email = contact.get("email", "")

    prompt = f"""
You are a professional job outreach assistant.

Write a polite, concise follow-up email to a recruiter.

Context:

Job title:
{job_title}

Company:
{company}

Recruiter name:
{recruiter_name or "Not available"}

Recruiter email:
{recruiter_email or "Not available"}

Original outreach email:
{original_draft or "Original email content is unavailable."}

Candidate:
A DevOps engineer with experience in cloud infrastructure,
AWS, GCP, Kubernetes, Terraform, Jenkins, Ansible,
CI/CD and infrastructure automation.

Instructions:
- Write a polite follow-up to the original outreach.
- Assume this is a follow-up to a previous email.
- Express continued interest in the opportunity.
- Keep the email concise and professional.
- Do not repeat the entire original email.
- Do not invent recruiter replies.
- Do not invent experience or achievements.
- Do not claim the recruiter has reviewed the resume.
- Do not claim the candidate has completed an interview.
- Do not include fake dates or deadlines.
- Do not mention that an AI wrote the email.
- Do not claim the resume is attached unless explicitly needed.
- Return exactly this format:

SUBJECT: ...

BODY:
...
"""

    return generate_response(prompt)


def get_contact_for_follow_up(job):

    contacts = job.get("contacts", [])

    email_contacts = [
        contact for contact in contacts
        if contact.get("channel") == "Email"
        and contact.get("sent") is True
        and contact.get("email")
    ]

    if not email_contacts:
        return None

    # Prefer the most recent email contact if ordering is available.
    return email_contacts[-1]


def main():

    print("\nAI Follow-up Draft Generator\n")

    tracker = normalize_list(load_json(TRACKER_FILE))
    approved_jobs = normalize_list(load_json(APPROVED_FILE))
    existing_drafts = normalize_list(load_json(FOLLOW_UP_DRAFTS_FILE))

    if not tracker:
        print("No tracker records found.")
        return

    due_jobs = find_due_jobs(tracker)

    print(f"Due jobs found: {len(due_jobs)}")

    if not due_jobs:
        print("No eligible follow-ups are currently due.")
        return

    generated_count = 0

    for job in due_jobs:

        job_link = job.get("job_link", "")

        # Avoid generating duplicate drafts for the same job
        existing_draft = next(
            (
                draft for draft in existing_drafts
                if draft.get("job_link") == job_link
                and draft.get("status") == "pending_review"
            ),
            None
        )

        if existing_draft:
            print(
                f"\nDraft already exists for: "
                f"{job.get('job_title', 'Unknown job')}"
            )
            continue

        contact = get_contact_for_follow_up(job)

        if not contact:
            print(
                f"\nNo email contact available for: "
                f"{job.get('job_title', 'Unknown job')}"
            )
            continue

        original_job = find_original_job(
            approved_jobs, job_link
        )

        original_draft = (
            extract_original_draft(original_job)
            if original_job
            else ""
        )

        print("\nGenerating follow-up for:")
        print(job.get("job_title", "Unknown job"))
        print("Contact:", contact.get("email"))

        try:
            generated_email = generate_follow_up_email(
                job, contact, original_draft
            )
        except Exception as e:
            print("AI generation failed:", e)
            continue

        draft_record = {
            "job_title": job.get("job_title", "Unknown job"),
            "company": job.get("company", "Unknown company"),
            "job_link": job_link,
            "recruiter_name": contact.get("name", ""),
            "recruiter_email": contact.get("email", ""),
            "follow_up_date": job.get("follow_up_date", ""),
            "generated_at": datetime.now().isoformat(),
            "draft": generated_email,
            "status": "pending_review",
            "approved": False,
            "sent": False,
        }

        existing_drafts.append(draft_record)
        generated_count += 1

        print("\n========== GENERATED DRAFT ==========\n")
        print(generated_email)
        print("\n====================================")

    if generated_count:

        save_json(
            FOLLOW_UP_DRAFTS_FILE,
            existing_drafts
        )

        print(f"\nNew drafts generated: {generated_count}")
        print(f"Saved to: {FOLLOW_UP_DRAFTS_FILE}")

    else:
        print("\nNo new drafts generated.")


if __name__ == "__main__":
    main()