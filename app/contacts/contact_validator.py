
import json
import re
from pathlib import Path
from collections import Counter


PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"

INPUT_FILE = DATA_DIR / "extracted_job_details.json"
OUTPUT_FILE = DATA_DIR / "validated_contacts.json"

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

# Generic addresses that may be used for recruitment.
RECRUITMENT_PREFIXES = {
    "careers",
    "career",
    "recruitment",
    "recruiting",
    "recruit",
    "hr",
    "jobs",
    "job",
    "talent",
    "hiring",
    "referrals",
}

# General-purpose addresses that should not be treated
# as recruiter contacts automatically.
NON_RECRUITMENT_PREFIXES = {
    "sales",
    "support",
    "info",
    "admin",
    "billing",
    "marketing",
    "contact",
    "hello",
    "help",
    "enquiry",
    "inquiry",
}

EMAIL_INVITATION_PATTERNS = [
    r"\bsend\s+(?:your\s+)?(?:resume|cv|profile)\s+to\b",
    r"\bemail\s+(?:your\s+)?(?:resume|cv|profile)\s+to\b",
    r"\bapply\s+(?:by|via)\s+email\b",
    r"\bemail\s+(?:me|us)\b",
    r"\bshare\s+(?:your\s+)?(?:resume|cv|profile)\s+at\b",
    r"\bforward\s+(?:your\s+)?(?:resume|cv|profile)\s+to\b",
    r"\bsend\s+applications?\s+to\b",
    r"\bmail\s+(?:your\s+)?(?:resume|cv)\s+to\b",
]


def load_jobs():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def get_job_text(job):
    fields = [
        job.get("page_title", ""),
        job.get("page_description", ""),
        job.get("description", ""),
        job.get("title", ""),
    ]

    return " ".join(
        str(value) for value in fields if value
    )


def classify_email(email):
    local_part = email.split("@", 1)[0].lower()

    if local_part in NON_RECRUITMENT_PREFIXES:
        return "non_recruitment_generic"

    if local_part in RECRUITMENT_PREFIXES:
        return "recruitment_generic"

    return "individual_or_other"


def has_explicit_email_invitation(text, email):
    text_lower = text.lower()
    email_lower = email.lower()

    email_position = text_lower.find(email_lower)

    if email_position == -1:
        return False

    # Inspect the text around the email address.
    start = max(0, email_position - 180)
    end = min(len(text_lower), email_position + len(email_lower) + 100)

    nearby_text = text_lower[start:end]

    return any(
        re.search(pattern, nearby_text)
        for pattern in EMAIL_INVITATION_PATTERNS
    )


def validate_job(job):
    text = get_job_text(job)

    emails = sorted({
        email for email in job.get("emails", [])
        if EMAIL_PATTERN.fullmatch(email)
    })

    # Also check the available extracted text.
    emails_from_text = set(EMAIL_PATTERN.findall(text))
    emails = sorted(set(emails) | emails_from_text)

    validated_emails = []

    for email in emails:
        email_type = classify_email(email)
        explicit_invitation = has_explicit_email_invitation(
            text, email
        )

        if email_type == "non_recruitment_generic":
            decision = "exclude_general_contact"

        elif explicit_invitation:
            decision = "eligible_for_manual_review"

        else:
            decision = "manual_review_no_explicit_invitation"

        validated_emails.append({
            "email": email,
            "email_type": email_type,
            "explicit_email_invitation": explicit_invitation,
            "decision": decision,
        })

    eligible_emails = [
        item for item in validated_emails
        if item["decision"] == "eligible_for_manual_review"
    ]

    dm_invitation = bool(
        job.get("linkedin_dm_invitation", False)
    )

    if eligible_emails:
        outreach_channel = "email_manual_review"

    elif dm_invitation:
        outreach_channel = "linkedin_dm_manual_review"

    elif validated_emails:
        outreach_channel = "manual_review"

    else:
        outreach_channel = "skip"

    return {
        **job,
        "validated_emails": validated_emails,
        "outreach_channel": outreach_channel,
        "contact_validation_status": "completed",
    }


def main():
    jobs = load_jobs()

    print(f"Loaded {len(jobs)} extracted jobs.")
    print("Validating contact information...\n")

    validated_jobs = [
        validate_job(job) for job in jobs
    ]

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            validated_jobs,
            file,
            indent=4,
            ensure_ascii=False,
        )

    channel_counts = Counter(
        job["outreach_channel"] for job in validated_jobs
    )

    total_emails = sum(
        len(job["validated_emails"])
        for job in validated_jobs
    )

    eligible_emails = sum(
        1
        for job in validated_jobs
        for email in job["validated_emails"]
        if email["decision"] == "eligible_for_manual_review"
    )

    print("=" * 55)
    print("CONTACT VALIDATION SUMMARY")
    print("=" * 55)
    print(f"Total jobs: {len(validated_jobs)}")
    print(f"Total valid email addresses: {total_emails}")
    print(f"Emails eligible for manual review: {eligible_emails}")

    print("\nOUTREACH CHANNELS")
    for channel, count in channel_counts.items():
        print(f"{channel}: {count}")

    print(f"\nSaved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
