import json
from pathlib import Path
from datetime import date, datetime

TRACKER_FILE = Path("data/outreach_tracker.json")


def load_tracker():
    if not TRACKER_FILE.exists():
        print("Outreach tracker not found.")
        return []

    try:
        with open(TRACKER_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        print("Unable to read tracker.")
        return []


def save_tracker(tracker):
    with open(TRACKER_FILE, "w", encoding="utf-8") as f:
        json.dump(tracker, f, indent=4, ensure_ascii=False)


def show_jobs(tracker):
    for i, job in enumerate(tracker, start=1):
        print(f"\n[{i}] {job.get('job_title', 'Unknown job')}")
        print(f"Company         : {job.get('company', 'Unknown')}")
        print(f"Outreach        : {job.get('outreach_status', 'Unknown')}")
        print(f"Reply           : {job.get('reply_status', 'Unknown')}")
        print(f"Follow-up date  : {job.get('follow_up_date', 'Not set')}")
        print(f"Follow-up status: {job.get('follow_up_status', 'Not scheduled')}")


def set_follow_up_date(tracker):

    show_jobs(tracker)

    try:
        selection = int(input("\nSelect job number: "))
    except ValueError:
        print("Invalid selection.")
        return

    if selection < 1 or selection > len(tracker):
        print("Invalid job number.")
        return

    job = tracker[selection - 1]

    date_input = input(
        "Enter follow-up date (YYYY-MM-DD), or leave blank to cancel: "
    ).strip()

    if not date_input:
        print("Cancelled.")
        return

    try:
        datetime.strptime(date_input, "%Y-%m-%d")
    except ValueError:
        print("Invalid date format.")
        return

    job["follow_up_date"] = date_input
    job["follow_up_status"] = "Scheduled"

    save_tracker(tracker)

    print("\nFollow-up date saved successfully.")


def mark_reply_received(tracker):

    show_jobs(tracker)

    try:
        selection = int(input("\nSelect job number: "))
    except ValueError:
        print("Invalid selection.")
        return

    if selection < 1 or selection > len(tracker):
        print("Invalid job number.")
        return

    job = tracker[selection - 1]

    job["reply_status"] = "Reply received"
    job["follow_up_status"] = "Cancelled - reply received"

    save_tracker(tracker)

    print("\nReply status updated.")


def mark_follow_up_completed(tracker):

    show_jobs(tracker)

    try:
        selection = int(input("\nSelect job number: "))
    except ValueError:
        print("Invalid selection.")
        return

    if selection < 1 or selection > len(tracker):
        print("Invalid job number.")
        return

    job = tracker[selection - 1]

    job["follow_up_status"] = "Completed"
    job["follow_up_date"] = ""

    save_tracker(tracker)

    print("\nFollow-up marked as completed.")


def show_due_follow_ups(tracker):

    today = date.today()
    due_jobs = []

    for job in tracker:

        follow_up_date = job.get("follow_up_date", "")
        reply_status = job.get("reply_status", "")

        if not follow_up_date:
            continue

        if reply_status == "Reply received":
            continue

        try:
            due_date = datetime.strptime(
                follow_up_date, "%Y-%m-%d"
            ).date()
        except ValueError:
            continue

        if due_date <= today and job.get("follow_up_status") != "Completed":
            due_jobs.append(job)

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

    tracker = load_tracker()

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