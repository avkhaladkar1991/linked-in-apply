import json
from pathlib import Path

INPUT_FILE = "data/outreach_drafts.json"
OUTPUT_FILE = "data/approved_outreach.json"


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        drafts = json.load(file)

    approved = []

    if not drafts:
        print("No outreach drafts found.")
        return

    # Only allow drafts that passed the quality validator
    eligible_drafts = [
        draft for draft in drafts
        if draft.get("quality_validation", {}).get("status") == "passed"
        and draft.get("approval_status") == "pending"
    ]

    rejected_by_validator = len(drafts) - len(eligible_drafts)

    print("=" * 80)
    print("HUMAN OUTREACH APPROVAL WORKFLOW")
    print("=" * 80)
    print(f"Total drafts             : {len(drafts)}")
    print(f"Quality-passed drafts    : {len(eligible_drafts)}")
    print(f"Excluded drafts          : {rejected_by_validator}")

    if not eligible_drafts:
        print("\nNo quality-passed drafts available for approval.")
        return

    for index, draft in enumerate(eligible_drafts, start=1):
        print("\n" + "=" * 80)
        print(f"DRAFT {index}/{len(eligible_drafts)}")
        print("=" * 80)

        print(f"\nJob: {draft.get('job_title')}")
        print(f"Match: {draft.get('match_percentage')}%")
        print(f"\nJob link: {draft.get('job_link')}")
        print(f"\nMatched skills: {draft.get('matched_skills')}")
        print(f"\nValidation: PASSED")
        print(f"\nEmail draft:\n")
        print(draft.get("email_draft", ""))

        while True:
            decision = input(
                "\nApprove this draft? (y/n/q): "
            ).strip().lower()

            if decision in ("y", "n", "q"):
                break

            print("Please enter y, n, or q.")

        if decision == "y":
            draft["approval_status"] = "approved"
            approved.append(draft)
            print("Draft approved.")

        elif decision == "n":
            print("Draft rejected.")

        elif decision == "q":
            print("Review stopped.")
            break

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            approved,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\n" + "=" * 80)
    print("APPROVAL SUMMARY")
    print("=" * 80)
    print(f"Approved drafts: {len(approved)}")
    print(f"Saved to: {OUTPUT_FILE}")
    print("=" * 80)


if __name__ == "__main__":
    main()