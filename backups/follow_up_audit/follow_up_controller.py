
import json
from pathlib import Path
from datetime import datetime

from app.gmail.email_sender import send_email

DRAFTS_FILE = Path("data/follow_up_drafts.json")
FOLLOW_UP_SENT_LOG = Path("data/follow_up_sent_log.json")


def load_json(path, default=None, strict=False):
    if default is None:
        default = []

    if not path.exists():
        return default

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if strict:
            if not isinstance(data, list):
                raise ValueError(f"Invalid JSON structure in {path}")

            if not all(isinstance(record, dict) for record in data):
                raise ValueError(f"Invalid records in {path}")

        return data

    except (json.JSONDecodeError, OSError) as e:
        if strict:
            raise ValueError(f"Cannot safely read {path}") from e

        print(f"Unable to read {path}")
        return default


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def extract_subject_body(draft_text):
    subject = ""
    body = ""

    lines = draft_text.splitlines()
    body_started = False
    body_lines = []

    for line in lines:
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

    for record in sent_log:
        if record.get("sent") is not True:
            continue

        if draft_id and record.get("draft_id") == draft_id:
            return True

        if (
            record.get("job_link") == draft.get("job_link")
            and record.get("recruiter_email", "").lower()
            == draft.get("recruiter_email", "").lower()
            and record.get("sent") is True
        ):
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

    print("\nSubject:")
    print(subject)

    print("\nBody:")
    print(body)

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
        print("\nEnter new body.")
        print("Type END on a separate line when finished.\n")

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


def main():
    drafts = load_json(DRAFTS_FILE)

    if not isinstance(drafts, list):
        print("Invalid follow-up drafts file format.")
        return

    if not all(isinstance(draft, dict) for draft in drafts):
        print("Invalid records in follow-up drafts file.")
        return

    # Fail closed if the sent-history file is corrupted or invalid.
    # A missing file is allowed on the first run.
    try:
        sent_log = load_json(FOLLOW_UP_SENT_LOG, strict=True)
    except ValueError as e:
        print(f"Sending blocked: {e}")
        return

    pending = [
        draft for draft in drafts
        if draft.get("status") == "pending_review"
        and draft.get("sent") is not True
    ]

    if not pending:
        print("No pending follow-up drafts.")
        return

    print(f"\nPending drafts: {len(pending)}")

    while True:
        pending = [
            draft for draft in drafts
            if draft.get("status") == "pending_review"
            and draft.get("sent") is not True
        ]

        if not pending:
            print("\nNo more pending drafts.")
            break

        print("\n========== PENDING FOLLOW-UPS ==========\n")

        for i, draft in enumerate(pending, start=1):
            print(f"[{i}] {draft.get('job_title', 'Unknown job')}")
            print(f"    Company   : {draft.get('company', 'Unknown')}")
            print(f"    Recipient : {draft.get('recruiter_email', 'Unknown')}")
            print()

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
            print("This follow-up appears to have already been sent.")
            draft["status"] = "sent"
            draft["sent"] = True
            save_json(DRAFTS_FILE, drafts)
            continue

        recipient = draft.get("recruiter_email", "").strip()

        if not recipient:
            print("No recipient email found. Cannot send.")
            continue

        subject, body = extract_subject_body(
            draft.get("draft", "")
        )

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

            elif action == "3":
                confirm = input(
                    "Type REJECT to reject this draft: "
                ).strip()

                if confirm == "REJECT":
                    draft["status"] = "rejected"
                    draft["approved"] = False

                    save_json(DRAFTS_FILE, drafts)
                    print("Draft rejected.")
                else:
                    print("Rejection cancelled.")

                break

            elif action == "4":
                break

            elif action == "1":
                print("\nFinal sending confirmation")
                print("Recipient:", recipient)
                print("Subject  :", subject)

                confirm = input(
                    "\nType SEND to send this follow-up email: "
                ).strip()

                if confirm != "SEND":
                    print("Sending cancelled.")
                    break

                # Re-read sent history immediately before sending.
                # Never interpret a corrupted log as an empty history.
                try:
                    sent_log = load_json(
                        FOLLOW_UP_SENT_LOG,
                        strict=True,
                    )
                except ValueError as e:
                    print(f"Sending blocked: {e}")
                    break

                if already_sent(draft, sent_log):
                    print("Duplicate detected. Sending blocked.")
                    draft["status"] = "sent"
                    draft["sent"] = True
                    save_json(DRAFTS_FILE, drafts)
                    break

                try:
                    send_email(
                        to_email=recipient,
                        subject=subject,
                        body=body,
                        resume_path=None,
                    )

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

                    sent_log.append(sent_record)
                    save_json(FOLLOW_UP_SENT_LOG, sent_log)

                    draft["status"] = "sent"
                    draft["approved"] = True
                    draft["sent"] = True
                    draft["sent_at"] = sent_record["sent_at"]

                    save_json(DRAFTS_FILE, drafts)

                    print("\nFollow-up email sent successfully.")
                    print("Sent record saved.")

                except Exception as e:
                    print("\nEmail sending failed:", e)
                    print("Draft remains pending review.")

                break

            else:
                print("Invalid action.")

    print("\nFollow-up controller completed.")


if __name__ == "__main__":
    main()
