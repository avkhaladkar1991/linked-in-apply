import json
import os
import tempfile
from pathlib import Path
from datetime import date, datetime

TRACKER_FILE = Path("data/outreach_tracker.json")


def load_tracker():
    if not TRACKER_FILE.exists():
        print("Outreach tracker not found.")
        return []
    try:
        with TRACKER_FILE.open("r", encoding="utf-8") as f:
            tracker = json.load(f)
        if not isinstance(tracker, list) or not all(isinstance(x, dict) for x in tracker):
            raise ValueError("Tracker must be a JSON list of objects")
        return tracker
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        raise ValueError("Unable to safely read tracker; no changes made.") from exc


def save_tracker(tracker):
    TRACKER_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{TRACKER_FILE.name}.", dir=str(TRACKER_FILE.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(tracker, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, TRACKER_FILE)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def show_jobs(tracker):
    for i, job in enumerate(tracker, start=1):
        print(f"\n[{i}] {job.get('job_title', 'Unknown job')}")
        print(f"Company         : {job.get('company', 'Unknown')}")
        print(f"Outreach        : {job.get('outreach_status', 'Unknown')}")
        print(f"Reply           : {job.get('reply_status', 'Unknown')}")
        print(f"Follow-up date  : {job.get('follow_up_date', 'Not set')}")
        print(f"Follow-up status: {job.get('follow_up_status', 'Not scheduled')}")


def _select_job(tracker):
    show_jobs(tracker)
    try:
        selection = int(input("\nSelect job number: "))
    except ValueError:
        print("Invalid selection.")
        return None
    if selection < 1 or selection > len(tracker):
        print("Invalid job number.")
        return None
    return tracker[selection - 1]


def set_follow_up_date(tracker):
    job = _select_job(tracker)
    if job is None:
        return
    if job.get("outreach_status") != "Email sent":
        print("Cannot schedule: initial email is not confirmed as sent.")
        return
    if job.get("reply_status") == "Reply received":
        print("Cannot schedule: recruiter reply already received.")
        return
    if job.get("follow_up_status") in ("Sent", "Completed", "Cancelled - reply received"):
        print("This follow-up is already closed.")
        return
    date_input = input("Enter follow-up date (YYYY-MM-DD), or leave blank to cancel: ").strip()
    if not date_input:
        print("Cancelled.")
        return
    try:
        parsed = datetime.strptime(date_input, "%Y-%m-%d").date()
    except ValueError:
        print("Invalid date format.")
        return
    if parsed <= date.today():
        print("Follow-up date must be in the future.")
        return
    job["follow_up_date"] = date_input
    job["follow_up_status"] = "Scheduled"
    save_tracker(tracker)
    print("\nFollow-up date saved successfully.")


def mark_reply_received(tracker):
    job = _select_job(tracker)
    if job is None:
        return
    job["reply_status"] = "Reply received"
    job["follow_up_status"] = "Cancelled - reply received"
    job["follow_up_date"] = ""
    save_tracker(tracker)
    print("\nReply status updated.")


def mark_follow_up_completed(tracker):
    job = _select_job(tracker)
    if job is None:
        return
    job["follow_up_status"] = "Completed"
    job["follow_up_date"] = ""
    save_tracker(tracker)
    print("\nFollow-up marked as completed.")


def get_due_follow_ups(tracker, today=None):
    today = today or date.today()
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


def show_due_follow_ups(tracker):
    due_jobs = get_due_follow_ups(tracker)
    print("\n========== FOLLOW-UPS DUE ==========\n")
    if not due_jobs:
        print("No follow-ups due today.")
        return
    for job in due_jobs:
        print(f"Job       : {job.get('job_title', 'Unknown')}")
        print(f"Company   : {job.get('company', 'Unknown')}")
        print(f"Due date  : {job.get('follow_up_date')}")
        print(f"Reply     : {job.get('reply_status')}")
        print("-" * 60)


def main():
    try:
        tracker = load_tracker()
    except ValueError as exc:
        print(exc)
        return
    if not tracker:
        print("No tracker records available.")
        return
    while True:
        print("\n========== FOLLOW-UP MANAGER ==========")
        print("1. View all tracked jobs")
        print("2. Schedule follow-up")
        print("3. Show due follow-ups")
        print("4. Mark reply received")
        print("5. Mark follow-up completed")
        print("6. Exit")
        choice = input("\nSelect option: ").strip()
        if choice == "1":
            show_jobs(tracker)
        elif choice == "2":
            set_follow_up_date(tracker)
        elif choice == "3":
            show_due_follow_ups(tracker)
        elif choice == "4":
            mark_reply_received(tracker)
        elif choice == "5":
            mark_follow_up_completed(tracker)
        elif choice == "6":
            print("Exiting Follow-up Manager.")
            break
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    main()
