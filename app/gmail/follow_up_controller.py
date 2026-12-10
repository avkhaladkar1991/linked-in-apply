import json
import os
import tempfile
from pathlib import Path
from datetime import datetime

from app.gmail.email_sender import send_email

DRAFTS_FILE = Path("data/follow_up_drafts.json")
FOLLOW_UP_SENT_LOG = Path("data/follow_up_sent_log.json")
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
        print(f"Unable to read {path}")
        return default
    if strict and (
        not isinstance(data, list) or not all(isinstance(x, dict) for x in data)
    ):
        raise ValueError(f"Invalid JSON structure or records in {path}")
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


def extract_subject_body(draft_text):
    subject = ""
    body_lines = []
    body_started = False
    for line in draft_text.splitlines():
        if line.strip().upper().startswith("SUBJECT:"):
            subject = line.split(":", 1)[1].strip()
        elif line.strip().upper() == "BODY:":
            body_started = True
        elif body_started:
            body_lines.append(line)
    body = "\n".join(body_lines).strip()
    if not subject:
        subject = "Follow-up regarding the job opportunity"
    if not body:
        body = draft_text.strip()
    return subject, body


def format_draft(subject, body):
    return f"SUBJECT: {subject}\n\nBODY:\n{body}"


def already_sent(draft, sent_log):
    draft_id = draft.get("draft_id")
    job_link = (draft.get("job_link") or "").strip()
    email = (draft.get("recruiter_email") or "").strip().lower()
    for record in sent_log:
        if record.get("sent") is not True:
            continue
        if draft_id and record.get("draft_id") == draft_id:
            return True
        record_link = (record.get("job_link") or "").strip()
        record_email = (record.get("recruiter_email") or "").strip().lower()
        if job_link and email and record_link == job_link and record_email == email:
            return True
    return False


def display_draft(draft, subject, body):
    print("\n" + "=" * 60)
    print("FOLLOW-UP REVIEW")
    print("=" * 60)
    print("Job       :", draft.get("job_title", "Unknown"))
    print("Company   :", draft.get("company", "Unknown"))
    print("Recipient :", draft.get("recruiter_email", "Unknown"))
    print("Recruiter :", draft.get("recruiter_name", "Unknown"))
    print("Scheduled :", draft.get("follow_up_date", "Unknown"))
    print("\nSubject:\n" + subject)
    print("\nBody:\n" + body)
    print("\n" + "=" * 60)


def edit_draft(subject, body):
    print("\nDraft editing:")
    print("1. Keep existing subject")
    print("2. Replace subject")
    print("3. Keep existing body")
    print("4. Replace body")
    choice = input("Select edit option (or Enter to continue): ").strip()
    if choice == "2":
        new_subject = input("Enter new subject: ").strip()
        if new_subject:
            subject = new_subject
    elif choice == "4":
        print("\nEnter new body. Type END on a separate line when finished.\n")
        lines = []
        while True:
            line = input()
            if line.strip() == "END":
                break
            lines.append(line)
        new_body = "\n".join(lines).strip()
        if new_body:
            body = new_body
    return subject, body


def sync_tracker_after_send(sent_record):
    """Best-effort immediate tracker update; sent log remains the source of truth."""
    if not TRACKER_FILE.exists():
        print("Tracker sync skipped: tracker file does not exist.")
        return
    tracker = load_json(TRACKER_FILE, strict=True)
    link = (sent_record.get("job_link") or "").strip()
    email = (sent_record.get("recruiter_email") or "").strip().lower()
    entry = next((x for x in tracker if x.get("job_link") == link and link), None)
    if entry is None:
        print("Tracker sync skipped: matching job was not found.")
        return
    history = entry.setdefault("follow_up_history", [])
    if not isinstance(history, list):
        history = entry["follow_up_history"] = []
    draft_id = sent_record.get("draft_id", "")
    if not any(x.get("draft_id") == draft_id for x in history if isinstance(x, dict)):
        history.append({
            "draft_id": draft_id,
            "recruiter_email": email,
            "sent_at": sent_record.get("sent_at", ""),
            "subject": sent_record.get("subject", ""),
            "job_link": link,
        })
    entry["follow_up_status"] = "Sent"
    entry["follow_up_date"] = ""
    entry["last_follow_up_sent_at"] = sent_record.get("sent_at", "")
    entry["follow_up_count"] = len(history)
    save_json(TRACKER_FILE, tracker)


def main():
    try:
        drafts = load_json(DRAFTS_FILE, strict=True)
        sent_log = load_json(FOLLOW_UP_SENT_LOG, strict=True)
    except ValueError as exc:
        print(f"Sending blocked: {exc}")
        return

    if not drafts:
        print("No follow-up drafts found.")
        return

    while True:
        pending = [
            d for d in drafts
            if d.get("status") == "pending_review" and d.get("sent") is not True
        ]
        if not pending:
            print("No more pending drafts.")
            break
        print(f"\nPending drafts: {len(pending)}")
        for i, draft in enumerate(pending, start=1):
            print(f"[{i}] {draft.get('job_title', 'Unknown job')}")
            print(f"    Company   : {draft.get('company', 'Unknown')}")
            print(f"    Recipient : {draft.get('recruiter_email', 'Unknown')}")
        print("[0] Exit")
        try:
            selection = int(input("Select draft to review: "))
        except ValueError:
            print("Invalid selection.")
            continue
        if selection == 0:
            break
        if selection < 1 or selection > len(pending):
            print("Invalid selection.")
            continue

        draft = pending[selection - 1]
        if already_sent(draft, sent_log):
            print("Duplicate detected. Sending blocked; draft needs manual reconciliation.")
            draft["status"] = "duplicate_blocked"
            save_json(DRAFTS_FILE, drafts)
            continue

        recipient = (draft.get("recruiter_email") or "").strip()
        if "@" not in recipient:
            print("Invalid or missing recipient email. Cannot send.")
            continue
        subject, body = extract_subject_body(draft.get("draft", ""))

        while True:
            display_draft(draft, subject, body)
            print("\nActions:")
            print("1. Approve and send")
            print("2. Edit draft")
            print("3. Reject draft")
            print("4. Back")
            action = input("Select action: ").strip()
            if action == "2":
                subject, body = edit_draft(subject, body)
                draft["draft"] = format_draft(subject, body)
                save_json(DRAFTS_FILE, drafts)
                continue
            if action == "3":
                if input("Type REJECT to reject this draft: ").strip() == "REJECT":
                    draft["status"] = "rejected"
                    draft["approved"] = False
                    save_json(DRAFTS_FILE, drafts)
                    print("Draft rejected.")
                else:
                    print("Rejection cancelled.")
                break
            if action == "4":
                break
            if action != "1":
                print("Invalid action.")
                continue

            print("\nFinal sending confirmation")
            print("Recipient:", recipient)
            print("Subject  :", subject)
            if input("\nType SEND to send this follow-up email: ").strip() != "SEND":
                print("Sending cancelled.")
                break

            try:
                sent_log = load_json(FOLLOW_UP_SENT_LOG, strict=True)
            except ValueError as exc:
                print(f"Sending blocked: {exc}")
                break
            if already_sent(draft, sent_log):
                print("Duplicate detected. Sending blocked.")
                draft["status"] = "duplicate_blocked"
                save_json(DRAFTS_FILE, drafts)
                break

            # Keep the SMTP operation separate from local persistence. Once SMTP
            # returns successfully, never put the draft back into pending state.
            try:
                send_email(
                    to_email=recipient, subject=subject, body=body, resume_path=None
                )
            except Exception as exc:
                print("\nEmail sending failed:", exc)
                print("Draft remains pending review.")
                break

            sent_record = {
                "draft_id": draft.get("draft_id", ""),
                "job_title": draft.get("job_title", ""),
                "company": draft.get("company", ""),
                "job_link": draft.get("job_link", ""),
                "recruiter_name": draft.get("recruiter_name", ""),
                "recruiter_email": recipient,
                "subject": subject,
                "sent": True,
                "sent_at": datetime.now().isoformat(),
                "type": "follow_up",
            }
            try:
                sent_log.append(sent_record)
                save_json(FOLLOW_UP_SENT_LOG, sent_log)
            except Exception as exc:
                # SMTP already returned success. Mark uncertain rather than
                # allowing an automatic retry that could send a duplicate.
                draft["status"] = "delivery_status_unknown"
                draft["approved"] = True
                draft["sent"] = False
                draft["delivery_error"] = str(exc)
                try:
                    save_json(DRAFTS_FILE, drafts)
                except Exception:
                    pass
                print("CRITICAL: SMTP accepted the message, but sent history could not be saved.")
                print("Do not retry automatically; reconcile with the mailbox first.")
                break

            draft["status"] = "sent"
            draft["approved"] = True
            draft["sent"] = True
            draft["sent_at"] = sent_record["sent_at"]
            try:
                save_json(DRAFTS_FILE, drafts)
            except Exception as exc:
                print("WARNING: Sent log saved, but draft update failed:", exc)
                print("The sent log will block a duplicate send on the next run.")

            try:
                sync_tracker_after_send(sent_record)
            except Exception as exc:
                print("WARNING: Could not update tracker immediately:", exc)
                print("Rebuild the tracker to reconcile from follow_up_sent_log.json.")

            print("\nFollow-up email sent successfully.")
            print("Sent record saved.")
            break

    print("\nFollow-up controller completed.")


if __name__ == "__main__":
    main()
