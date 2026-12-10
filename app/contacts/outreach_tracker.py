import json
import os
import tempfile
from pathlib import Path

APPROVED_FILE = Path("data/approved_outreach.json")
SENT_LOG_FILE = Path("data/outreach_sent_log.json")
LINKEDIN_QUEUE_FILE = Path("data/linkedin_outreach_queue.json")
FOLLOW_UP_SENT_LOG_FILE = Path("data/follow_up_sent_log.json")
TRACKER_FILE = Path("data/outreach_tracker.json")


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
        print(f"Warning: Could not read {path}")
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
        if not all(isinstance(item, dict) for item in data):
            raise ValueError("JSON list contains non-object records")
        return data
    if isinstance(data, dict):
        for key in ("jobs", "records", "entries", "outreach"):
            if isinstance(data.get(key), list):
                if not all(isinstance(item, dict) for item in data[key]):
                    raise ValueError(f"{key} contains non-object records")
                return data[key]
    raise ValueError("Expected a list of records or a supported JSON wrapper")


def get_job_link(job):
    return job.get("job_link") or job.get("job_url") or job.get("link") or ""


def get_job_title(job):
    return job.get("job_title") or job.get("title") or job.get("position") or "Unknown Job"


def get_company(job):
    return job.get("company") or job.get("company_name") or "Unknown Company"


def find_existing_tracker_entry(existing, job_link):
    return next((entry for entry in existing if entry.get("job_link") == job_link), None)


def _ensure_entry(tracker, existing_tracker, source):
    link = get_job_link(source)
    if not link:
        return None
    entry = find_existing_tracker_entry(tracker, link)
    if entry is None:
        old = find_existing_tracker_entry(existing_tracker, link)
        entry = old.copy() if old else {
            "job_link": link,
            "reply_status": "No reply recorded",
            "follow_up_status": "Not scheduled",
            "application_status": "Not updated",
            "notes": "",
            "follow_up_date": "",
            "contacts": [],
        }
        tracker.append(entry)
    entry["job_link"] = link
    entry.setdefault("job_title", get_job_title(source))
    entry.setdefault("company", get_company(source))
    entry.setdefault("outreach_status", "Not contacted")
    entry.setdefault("reply_status", "No reply recorded")
    entry.setdefault("follow_up_status", "Not scheduled")
    entry.setdefault("application_status", "Not updated")
    entry.setdefault("notes", "")
    entry.setdefault("follow_up_date", "")
    if not isinstance(entry.get("contacts"), list):
        entry["contacts"] = []
    return entry


def apply_follow_up_sent_records(tracker, records):
    """Apply confirmed follow-up sends idempotently to matching tracker entries."""
    for record in records:
        if record.get("sent") is not True:
            continue
        link = get_job_link(record)
        email = (record.get("recruiter_email") or "").strip().lower()
        if not link:
            continue
        entry = find_existing_tracker_entry(tracker, link)
        if entry is None:
            continue
        history = entry.setdefault("follow_up_history", [])
        if not isinstance(history, list):
            history = entry["follow_up_history"] = []
        key = record.get("draft_id") or f"{link}|{email}|{record.get('sent_at', '')}"
        already_recorded = any(
            (item.get("draft_id") or f"{item.get('job_link', '')}|"
             f"{(item.get('recruiter_email') or '').lower()}|{item.get('sent_at', '')}") == key
            for item in history if isinstance(item, dict)
        )
        if not already_recorded:
            history.append({
                "draft_id": record.get("draft_id", ""),
                "recruiter_email": record.get("recruiter_email", ""),
                "sent_at": record.get("sent_at", ""),
                "subject": record.get("subject", ""),
                "job_link": link,
            })
        entry["follow_up_status"] = "Sent"
        entry["follow_up_date"] = ""
        entry["last_follow_up_sent_at"] = record.get("sent_at", "")
        entry["follow_up_count"] = len(history)
    return tracker


def build_tracker():
    print("\nBuilding Outreach Tracker...\n")
    # Existing data files are authoritative inputs. A malformed file must not
    # be silently treated as empty, or a rebuild could discard user data.
    approved_jobs = normalize_list(load_json(APPROVED_FILE, strict=True))
    sent_logs = normalize_list(load_json(SENT_LOG_FILE, strict=True))
    linkedin_queue = normalize_list(load_json(LINKEDIN_QUEUE_FILE, strict=True))
    existing_tracker = normalize_list(load_json(TRACKER_FILE, strict=True))
    follow_up_logs = normalize_list(load_json(FOLLOW_UP_SENT_LOG_FILE, strict=True))

    tracker = []
    for job in approved_jobs:
        entry = _ensure_entry(tracker, existing_tracker, job)
        if entry is not None and "match_percentage" in job:
            entry["match_percentage"] = job["match_percentage"]

    for sent in sent_logs:
        entry = _ensure_entry(tracker, existing_tracker, sent)
        if entry is None or sent.get("sent") is not True:
            continue
        entry["outreach_status"] = "Email sent"
        email = (sent.get("recipient") or sent.get("to_email") or sent.get("email") or "").strip()
        if email and not any(
            isinstance(c, dict) and (c.get("email") or "").lower() == email.lower()
            and c.get("channel") == "Email" for c in entry["contacts"]
        ):
            contact = {
                "name": sent.get("recruiter_name") or sent.get("contact_name") or "",
                "email": email, "channel": "Email", "source": sent.get("source", ""),
                "sent": True,
            }
            sent_date = sent.get("sent_at") or sent.get("timestamp") or sent.get("date") or ""
            if sent_date:
                contact["sent_date"] = sent_date
            entry["contacts"].append(contact)

    for queued in linkedin_queue:
        entry = _ensure_entry(tracker, existing_tracker, queued)
        if entry is None:
            continue
        if entry.get("outreach_status") != "Email sent":
            entry["outreach_status"] = "LinkedIn handoff prepared"
        linkedin_url = (
            queued.get("linkedin_url")
            or queued.get("linkedin_profile")
            or ""
        )
        if linkedin_url and not any(
            isinstance(c, dict) and c.get("linkedin_url") == linkedin_url
            for c in entry["contacts"]
        ):
            entry["contacts"].append({
                "name": queued.get("recruiter_name") or queued.get("contact_name") or "",
                "linkedin_url": linkedin_url, "channel": "LinkedIn",
                "sent": False, "status": "Manual outreach pending",
            })

    for old_entry in existing_tracker:
        link = old_entry.get("job_link")
        if link and not find_existing_tracker_entry(tracker, link):
            tracker.append(old_entry.copy())

    apply_follow_up_sent_records(tracker, follow_up_logs)
    save_json(TRACKER_FILE, tracker)

    email_sent = sum(e.get("outreach_status") == "Email sent" for e in tracker)
    linkedin_pending = sum(e.get("outreach_status") == "LinkedIn handoff prepared" for e in tracker)
    awaiting_reply = sum(e.get("reply_status") == "Awaiting reply" for e in tracker)
    print(f"Tracker entries: {len(tracker)}")
    print(f"Saved to: {TRACKER_FILE}")
    print("\n========== OUTREACH SUMMARY ==========\n")
    for entry in tracker:
        print(f"Job       : {entry.get('job_title')}")
        print(f"Company   : {entry.get('company')}")
        print(f"Outreach  : {entry.get('outreach_status')}")
        print(f"Reply     : {entry.get('reply_status')}")
        print(f"Follow-up : {entry.get('follow_up_status')}")
        print(f"Apply     : {entry.get('application_status')}")
        print("-" * 50)
    print("\nTotal tracked jobs:", len(tracker))
    print("Email outreach:", email_sent)
    print("LinkedIn handoffs:", linkedin_pending)
    print("Awaiting replies:", awaiting_reply)


if __name__ == "__main__":
    build_tracker()
