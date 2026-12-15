
import json
import re
import html
from pathlib import Path

INPUT_FILE = Path("data/shortlisted_jobs.json")
OUTPUT_FILE = Path("data/outreach_channels.json")

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

DM_PATTERNS = [
    r"\bdm me\b",
    r"\bsend me (a )?dm\b",
    r"\bsend me a direct message\b",
    r"\bmessage me on linkedin\b",
    r"\breach out to me via linkedin\b",
    r"\bcontact me via linkedin message\b",
    r"\bdirect message me\b",
]

EMAIL_KEYWORDS = [
    "email your resume",
    "email your cv",
    "send your resume to",
    "send your cv to",
    "apply via email",
    "email me",
]

# Only inspect fields likely to contain the actual job-post content.
POST_TEXT_FIELDS = [
    "title",
    "description",
    "page_content",
    "post_content",
    "job_description",
    "content",
    "text",
    "full_text",
]


def clean_text(value):
    """Remove HTML markup and decode HTML entities."""
    if not isinstance(value, str):
        return ""

    value = html.unescape(value)
    value = re.sub(r"<[^>]+>", " ", value)
    return value


def get_post_text(job):
    """Collect only actual post-content fields."""
    parts = []

    for field in POST_TEXT_FIELDS:
        value = job.get(field)

        if isinstance(value, str) and value.strip():
            parts.append(clean_text(value))

    return "\n".join(parts)


def detect_channel(job):
    post_text = get_post_text(job)
    text_lower = post_text.lower()

    emails = sorted({
        email.lower()
        for email in EMAIL_PATTERN.findall(post_text)
    })

    # Email takes priority when an address is explicitly present.
    if emails:
        return {
            "channel": "EMAIL",
            "emails": emails,
            "reason": "Email address found in job-post content."
        }

    dm_requested = any(
        re.search(pattern, text_lower, re.IGNORECASE)
        for pattern in DM_PATTERNS
    )

    if dm_requested:
        return {
            "channel": "LINKEDIN_DM",
            "emails": [],
            "reason": "Explicit LinkedIn DM invitation found."
        }

    email_requested = any(
        keyword in text_lower for keyword in EMAIL_KEYWORDS
    )

    if email_requested:
        return {
            "channel": "MANUAL_REVIEW",
            "emails": [],
            "reason": "Email application requested, but no email address found."
        }

    return {
        "channel": "SKIP",
        "emails": [],
        "reason": "No recruiter email or explicit LinkedIn DM invitation found."
    }


def main():
    if not INPUT_FILE.exists():
        print(f"Input file not found: {INPUT_FILE}")
        return

    with INPUT_FILE.open("r", encoding="utf-8") as file:
        shortlisted_jobs = json.load(file)

    results = []

    for job in shortlisted_jobs:
        detection = detect_channel(job)

        result = job.copy()
        result["outreach_channel"] = detection["channel"]
        result["contact_emails"] = detection["emails"]
        result["channel_reason"] = detection["reason"]

        results.append(result)

        print(
            f'{detection["channel"]:12} | '
            f'{job.get("title", "Untitled job")}'
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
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
    skip_count = sum(
        job["outreach_channel"] == "SKIP" for job in results
    )

    print("\n" + "=" * 50)
    print("OUTREACH CHANNEL DETECTION SUMMARY")
    print("=" * 50)
    print(f"Jobs processed:       {len(results)}")
    print(f"Email jobs:           {email_count}")
    print(f"LinkedIn DM jobs:     {dm_count}")
    print(f"Manual review:        {review_count}")
    print(f"Skipped:              {skip_count}")
    print(f"Saved to:             {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
