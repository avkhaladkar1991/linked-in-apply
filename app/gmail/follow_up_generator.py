import hashlib
import json
import os
import tempfile
from pathlib import Path
from datetime import date, datetime

from app.llm.ollama_client import generate_response

TRACKER_FILE = Path("data/outreach_tracker.json")
APPROVED_FILE = Path("data/approved_outreach.json")
FOLLOW_UP_DRAFTS_FILE = Path("data/follow_up_drafts.json")
FOLLOW_UP_SENT_LOG = Path("data/follow_up_sent_log.json")


def load_json(path, default=None, strict=False):
    if default is None:
        default = []
    path = Path(path)
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        if strict:
            raise ValueError(f"Cannot safely read {path}") from exc
        print(f"Warning: Unable to read {path}")
        return default
    if strict and not isinstance(data, (list, dict)):
        raise ValueError(f"Invalid JSON structure in {path}")
    return data


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def normalize_list(data):
    if isinstance(data, list):
        if all(isinstance(x, dict) for x in data):
            return data
        raise ValueError("JSON list contains non-object records")
    if isinstance(data, dict):
        for key in ("jobs", "records", "entries"):
            if isinstance(data.get(key), list) and all(
                isinstance(x, dict) for x in data[key]
            ):
                return data[key]
    raise ValueError("Expected a list of JSON objects")


def find_due_jobs(tracker):
    today = date.today()
    due_jobs = []
    for job in tracker:
        follow_up_date = job.get("follow_up_date", "")
        if not follow_up_date or job.get("outreach_status") != "Email sent":
            continue
        if job.get("reply_status") == "Reply received":
            continue
        if job.get("follow_up_status") in (
            "Completed", "Sent", "Cancelled - reply received"
        ):
            continue
        try:
            due_date = datetime.strptime(follow_up_date, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            continue
        if due_date <= today:
            due_jobs.append(job)
    return due_jobs


def find_original_job(approved_jobs, job_link):
    for job in approved_jobs:
        original_link = job.get("job_link") or job.get("job_url") or job.get("link") or ""
        if original_link == job_link:
            return job
    return None


def extract_original_draft(job):
    if not isinstance(job, dict):
        return ""
    for key in ("draft", "email_draft", "outreach_draft", "message", "body"):
        value = job.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def generate_follow_up_email(job, contact, original_draft):
    prompt = f"""
You are a professional job outreach assistant.
Write a polite, concise follow-up email to a recruiter.

Job title: {job.get("job_title", "the opportunity")}
Company: {job.get("company", "the company")}
Recruiter name: {contact.get("name", "Not available")}
Original outreach email:
{original_draft or "Original email content is unavailable."}

Use only facts supported by the original outreach and candidate context.
Do not invent recruiter replies, interviews, achievements, resume review, dates,
deadlines, or attachments. Express continued interest. Keep it concise.
Return exactly:
SUBJECT: ...

BODY:
...
"""
    return generate_response(prompt)


def get_contact_for_follow_up(job):
    contacts = job.get("contacts", [])
    if not isinstance(contacts, list):
        return None
    email_contacts = [
        c for c in contacts
        if isinstance(c, dict) and c.get("channel") == "Email"
        and c.get("sent") is True and c.get("email")
    ]
    return email_contacts[-1] if email_contacts else None


def make_draft_id(job_link, email, follow_up_date):
    raw = f"{job_link.strip()}|{email.strip().lower()}|{follow_up_date.strip()}"
    return "followup-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


def main():
    print("\nAI Follow-up Draft Generator\n")
    try:
        tracker = normalize_list(load_json(TRACKER_FILE, strict=True))
        approved_jobs = normalize_list(load_json(APPROVED_FILE, strict=True))
        existing_drafts = normalize_list(load_json(FOLLOW_UP_DRAFTS_FILE, strict=True))
        sent_log = normalize_list(load_json(FOLLOW_UP_SENT_LOG, strict=True))
    except ValueError as exc:
        print(f"Draft generation blocked: {exc}")
        return

    due_jobs = find_due_jobs(tracker)
    print(f"Due jobs found: {len(due_jobs)}")
    if not due_jobs:
        print("No eligible follow-ups are currently due.")
        return

    existing_ids = {d.get("draft_id") for d in existing_drafts if d.get("draft_id")}
    existing_keys = {
        (d.get("job_link", ""), (d.get("recruiter_email") or "").strip().lower())
        for d in existing_drafts
    }
    sent_keys = {
        (r.get("job_link", ""), (r.get("recruiter_email") or "").strip().lower())
        for r in sent_log if r.get("sent") is True
    }

    generated_count = 0
    for job in due_jobs:
        job_link = job.get("job_link", "")
        contact = get_contact_for_follow_up(job)
        if not job_link or not contact:
            print(f"\nNo valid job link/email contact for: {job.get('job_title', 'Unknown job')}")
            continue
        email = contact.get("email", "").strip()
        if "@" not in email:
            print(f"\nInvalid recruiter email for: {job.get('job_title', 'Unknown job')}")
            continue
        follow_up_date = job.get("follow_up_date", "")
        draft_id = make_draft_id(job_link, email, follow_up_date)
        key = (job_link, email.lower())
        if draft_id in existing_ids or key in existing_keys or key in sent_keys:
            print(f"\nDraft or sent follow-up already exists for: {job.get('job_title', 'Unknown job')}")
            continue

        original_job = find_original_job(approved_jobs, job_link)
        original_draft = extract_original_draft(original_job)
        print("\nGenerating follow-up for:")
        print(job.get("job_title", "Unknown job"))
        print("Contact:", email)
        try:
            generated_email = generate_follow_up_email(job, contact, original_draft)
        except Exception as exc:
            print("AI generation failed:", exc)
            continue
        if not isinstance(generated_email, str) or not generated_email.strip():
            print("AI generation returned an empty draft.")
            continue

        existing_drafts.append({
            "draft_id": draft_id,
            "job_title": job.get("job_title", "Unknown job"),
            "company": job.get("company", "Unknown company"),
            "job_link": job_link,
            "recruiter_name": contact.get("name", ""),
            "recruiter_email": email,
            "follow_up_date": follow_up_date,
            "generated_at": datetime.now().isoformat(),
            "draft": generated_email,
            "status": "pending_review",
            "approved": False,
            "sent": False,
        })
        existing_ids.add(draft_id)
        existing_keys.add(key)
        generated_count += 1
        print("\n========== GENERATED DRAFT ==========\n")
        print(generated_email)
        print("\n====================================")

    if generated_count:
        save_json(FOLLOW_UP_DRAFTS_FILE, existing_drafts)
        print(f"\nNew drafts generated: {generated_count}")
        print(f"Saved to: {FOLLOW_UP_DRAFTS_FILE}")
    else:
        print("\nNo new drafts generated.")


if __name__ == "__main__":
    main()
