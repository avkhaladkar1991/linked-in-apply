
import json
import re
from pathlib import Path

INPUT_FILE = "data/shortlisted_jobs.json"
APPROVED_FILE = "data/approved_outreach.json"
OUTPUT_FILE = "data/outreach_channels.json"

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

# Only explicit instructions to contact someone through LinkedIn DM.
DM_PATTERNS = [
    r"\bdm me\b",
    r"\bsend me (a )?dm\b",
    r"\bsend me a direct message\b",
    r"\bmessage me on linkedin\b",
    r"\breach out to me via linkedin\b",
    r"\bcontact me via linkedin message\b",
]

EMAIL_KEYWORDS = [
    "email your resume",
    "email your cv",
    "send your resume to",
    "send your cv to",
    "apply via email",
    "email me",
]


def collect_text(obj):
    if isinstance(obj, dict):
        return " ".join(collect_text(value) for value in obj.values())

    if isinstance(obj, list):
        return " ".join(collect_text(item) for item in obj)

    if isinstance(obj, str):
        return obj

    return ""


def detect_channel(job):
    text_content = collect_text(job)
    text_lower = text_content.lower()

    emails = sorted(set(EMAIL_PATTERN.findall(text_content)))

    if emails:
        return {
            "channel": "EMAIL",
            "emails": emails,
            "reason": "Email address found; verify recipient and source before outreach.",
        }

    dm_requested = any(
        re.search(pattern, text_lower, re.IGNORECASE)
        for pattern in DM_PATTERNS
    )

    if dm_requested:
        return {
            "channel": "LINKEDIN_DM",
            "emails": [],
            "reason": "Explicit LinkedIn DM invitation found.",
        }

    email_requested = any(
        keyword in text_lower for keyword in EMAIL_KEYWORDS
    )

    if email_requested:
        return {
            "channel": "MANUAL_REVIEW",
            "emails": [],
            "reason": "Email application requested, but no email address found.",
        }

    return {
        "channel": "MANUAL_REVIEW",
        "emails": [],
        "reason": "No verified outreach channel identified.",
    }


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        shortlisted_jobs = json.load(file)

    with open(APPROVED_FILE, "r", encoding="utf-8") as file:
        approved_jobs = json.load(file)

    approved_links = {
        job.get("job_link")
        for job in approved_jobs
        if job.get("job_link")
    }

    approved_titles = {
        job.get("job_title")
        for job in approved_jobs
        if job.get("job_title")
    }

    jobs = [
        job for job in shortlisted_jobs
        if (
            job.get("link") in approved_links
            or (
                not job.get("link")
                and job.get("title") in approved_titles
            )
        )
    ]

    results = []

    for job in jobs:
        detection = detect_channel(job)

        result = job.copy()
        result["outreach_channel"] = detection["channel"]
        result["contact_emails"] = detection["emails"]
        result["channel_reason"] = detection["reason"]

        results.append(result)

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    email_count = sum(
        job["outreach_channel"] == "EMAIL" for job in results
    )

    dm_count = sum(
        job["outreach_channel"] == "LINKEDIN_DM" for job in results
    )

    review_count = sum(
        job["outreach_channel"] == "MANUAL_REVIEW" for job in results
    )

    print("=" * 50)
    print("Outreach channel detection completed")
    print("=" * 50)
    print(f"Approved jobs processed: {len(results)}")
    print(f"Email jobs: {email_count}")
    print(f"LinkedIn DM jobs: {dm_count}")
    print(f"Manual review: {review_count}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
