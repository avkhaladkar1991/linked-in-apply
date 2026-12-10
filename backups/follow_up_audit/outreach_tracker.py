import json
from pathlib import Path
from datetime import datetime

APPROVED_FILE = Path("data/approved_outreach.json")
SENT_LOG_FILE = Path("data/outreach_sent_log.json")
LINKEDIN_QUEUE_FILE = Path("data/linkedin_outreach_queue.json")
TRACKER_FILE = Path("data/outreach_tracker.json")

TRACKER_FILE.parent.mkdir(parents=True, exist_ok=True)


def load_json(path, default=None):
    if default is None:
        default = []

    if not path.exists():
        return default

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        print(f"Warning: Could not read {path}")
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def normalize_list(data):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        # Support common JSON wrappers
        for key in ("jobs", "records", "entries", "outreach"):
            if isinstance(data.get(key), list):
                return data[key]

    return []


def get_job_link(job):
    return (
        job.get("job_link")
        or job.get("job_url")
        or job.get("link")
        or ""
    )


def get_job_title(job):
    return (
        job.get("job_title")
        or job.get("title")
        or job.get("position")
        or "Unknown Job"
    )


def get_company(job):
    return job.get("company") or job.get("company_name") or "Unknown Company"


def find_existing_tracker_entry(existing, job_link):
    for entry in existing:
        if entry.get("job_link") == job_link:
            return entry

    return None


def build_tracker():

    print("\nBuilding Outreach Tracker...\n")

    approved_jobs = normalize_list(load_json(APPROVED_FILE))
    sent_logs = normalize_list(load_json(SENT_LOG_FILE))
    linkedin_queue = normalize_list(load_json(LINKEDIN_QUEUE_FILE))
    existing_tracker = normalize_list(load_json(TRACKER_FILE))

    tracker = []

    # Build tracker entries from approved jobs
    for job in approved_jobs:

        job_link = get_job_link(job)

        if not job_link:
            continue

        existing = find_existing_tracker_entry(
            existing_tracker, job_link
        )

        # Preserve existing manually maintained information
        if existing:
            entry = existing.copy()
        else:
            entry = {}

        entry["job_link"] = job_link
        entry["job_title"] = get_job_title(job)
        entry["company"] = get_company(job)

        entry.setdefault("outreach_status", "Not contacted")
        entry.setdefault("reply_status", "No reply recorded")
        entry.setdefault("follow_up_status", "Not scheduled")
        entry.setdefault("application_status", "Not updated")
        entry.setdefault("notes", "")
        entry.setdefault("follow_up_date", "")

        # Preserve the match percentage if available
        if "match_percentage" in job:
            entry["match_percentage"] = job["match_percentage"]

        contacts = entry.get("contacts", [])

        if not isinstance(contacts, list):
            contacts = []

        entry["contacts"] = contacts

        tracker.append(entry)

    # Update tracker using sent-email logs
    for sent in sent_logs:

        job_link = get_job_link(sent)

        if not job_link:
            continue

        entry = find_existing_tracker_entry(tracker, job_link)

        if not entry:
            # A sent job might no longer exist in approved jobs
            entry = find_existing_tracker_entry(
                existing_tracker, job_link
            )

            if entry:
                entry = entry.copy()
            else:
                entry = {
                    "job_link": job_link,
                    "job_title": get_job_title(sent),
                    "company": get_company(sent),
                    "reply_status": "No reply recorded",
                    "follow_up_status": "Not scheduled",
                    "application_status": "Not updated",
                    "notes": "",
                    "follow_up_date": "",
                    "contacts": [],
                }

            tracker.append(entry)

        # Only treat confirmed successful send records as sent
        if sent.get("sent") is True:

            entry["outreach_status"] = "Email sent"

            email = sent.get("recipient") or sent.get("to_email") or sent.get("email") or ""

            contact = {
                "name": sent.get("recruiter_name") or sent.get("contact_name") or "",
                "email": email,
                "channel": "Email",
                "source": sent.get("source", ""),
                "sent": True,
            }

            # Preserve timestamp if it exists in original log
            sent_date = (
                sent.get("sent_at")
                or sent.get("timestamp")
                or sent.get("date")
                or ""
            )

            if sent_date:
                contact["sent_date"] = sent_date

            # Avoid duplicate contact entries
            contact_exists = any(
                c.get("email", "").lower() == email.lower()
                and email
                for c in entry.get("contacts", [])
            )

            if email and not contact_exists:
                entry.setdefault("contacts", []).append(contact)

    # Update tracker using LinkedIn manual handoff queue
    for queued in linkedin_queue:

        job_link = get_job_link(queued)

        if not job_link:
            continue

        entry = find_existing_tracker_entry(tracker, job_link)

        if not entry:
            entry = find_existing_tracker_entry(
                existing_tracker, job_link
            )

            if entry:
                entry = entry.copy()
            else:
                entry = {
                    "job_link": job_link,
                    "job_title": get_job_title(queued),
                    "company": get_company(queued),
                    "reply_status": "No reply recorded",
                    "follow_up_status": "Not scheduled",
                    "application_status": "Not updated",
                    "notes": "",
                    "follow_up_date": "",
                    "contacts": [],
                }

            tracker.append(entry)

        # Do not overwrite an email-sent status
        if entry.get("outreach_status") != "Email sent":
            entry["outreach_status"] = "LinkedIn handoff prepared"

        linkedin_contact = {
            "name": queued.get("recruiter_name") or queued.get("contact_name") or "",
            "linkedin_url": queued.get("linkedin_url") or "",
            "channel": "LinkedIn",
            "sent": False,
            "status": "Manual outreach pending",
        }

        linkedin_url = linkedin_contact["linkedin_url"]

        contact_exists = any(
            c.get("linkedin_url") == linkedin_url
            and linkedin_url
            for c in entry.get("contacts", [])
        )

        if linkedin_url and not contact_exists:
            entry.setdefault("contacts", []).append(linkedin_contact)

    # Preserve old tracker entries not currently in approved/sent/queue
    for old_entry in existing_tracker:

        job_link = old_entry.get("job_link")

        if not job_link:
            continue

        if not find_existing_tracker_entry(tracker, job_link):
            tracker.append(old_entry)

    # Save
    save_json(TRACKER_FILE, tracker)

    print(f"Tracker entries: {len(tracker)}")
    print(f"Saved to: {TRACKER_FILE}")

    print("\n========== OUTREACH SUMMARY ==========\n")

    email_sent = 0
    linkedin_pending = 0
    awaiting_reply = 0

    for entry in tracker:

        print(f"Job       : {entry.get('job_title')}")
        print(f"Company   : {entry.get('company')}")
        print(f"Outreach  : {entry.get('outreach_status')}")
        print(f"Reply     : {entry.get('reply_status')}")
        print(f"Follow-up : {entry.get('follow_up_status')}")
        print(f"Apply     : {entry.get('application_status')}")
        print("-" * 50)

        if entry.get("outreach_status") == "Email sent":
            email_sent += 1

        if entry.get("outreach_status") == "LinkedIn handoff prepared":
            linkedin_pending += 1

        if entry.get("reply_status") == "Awaiting reply":
            awaiting_reply += 1

    print("\nTotal tracked jobs:", len(tracker))
    print("Email outreach:", email_sent)
    print("LinkedIn handoffs:", linkedin_pending)
    print("Awaiting replies:", awaiting_reply)


if __name__ == "__main__":
    build_tracker()