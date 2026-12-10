import json
import re
from pathlib import Path

INPUT_FILE = "data/extracted_emails.json"
OUTPUT_FILE = "data/email_contact_candidates.json"

GENERIC_PREFIXES = {
    "hello", "info", "contact", "support", "admin",
    "enquiry", "enquiries", "general", "office",
}

RECRUITMENT_PREFIXES = {
    "careers", "career", "jobs", "job", "hr",
    "recruitment", "recruiting", "talent", "hiring",
}

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
)


def classify_email(email):
    if not isinstance(email, str):
        return "invalid"

    email = email.strip().lower()

    if not EMAIL_PATTERN.fullmatch(email):
        return "invalid"

    local_part = email.split("@", 1)[0]
    prefix = local_part.split("+", 1)[0].split(".", 1)[0]

    if prefix in GENERIC_PREFIXES:
        return "generic"

    if prefix in RECRUITMENT_PREFIXES:
        return "recruitment"

    return "individual_or_other"


def rank_email(email_record):
    category = classify_email(email_record.get("email", ""))

    return {
        "individual_or_other": 1,
        "recruitment": 2,
        "generic": 3,
        "invalid": 4,
    }[category]


def get_sources(email_record):
    sources = email_record.get("sources")

    if isinstance(sources, list):
        return sources

    # Compatibility with older extracted_emails.json files.
    legacy_source = {
        "source_title": email_record.get("source_title"),
        "source_link": email_record.get("source_link"),
        "source_snippet": email_record.get("source_snippet"),
        "search_query": email_record.get("search_query"),
    }

    if any(value for value in legacy_source.values()):
        return [legacy_source]

    return []


def build_candidates(emails):
    unique = {}

    for record in emails:
        if not isinstance(record, dict):
            continue

        email = record.get("email")

        if classify_email(email) == "invalid":
            continue

        email = email.strip().lower()

        if email not in unique:
            unique[email] = {
                "email": email,
                "contact_type": classify_email(email),
                "verification_status": "unverified",
                "sources": [],
            }

        for source in get_sources(record):
            if source not in unique[email]["sources"]:
                unique[email]["sources"].append(source)

    candidates = sorted(
        unique.values(),
        key=rank_email,
    )

    # Preserve legacy source fields for downstream compatibility.
    for candidate in candidates:
        first_source = (
            candidate["sources"][0]
            if candidate["sources"]
            else {}
        )

        candidate.update({
            "source_title": first_source.get("source_title"),
            "source_link": first_source.get("source_link"),
            "source_snippet": first_source.get("source_snippet"),
            "search_query": first_source.get("search_query"),
        })

    return candidates


def main():
    input_path = Path(INPUT_FILE)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with input_path.open("r", encoding="utf-8") as file:
        jobs = json.load(file)

    if not isinstance(jobs, list):
        raise ValueError("Expected a list of extracted job records.")

    output = []

    for index, job in enumerate(jobs, start=1):
        print(f"\n[{index}/{len(jobs)}] {job.get('job_title')}")

        candidates = build_candidates(job.get("emails", []))

        for candidate in candidates:
            print(
                f"  - {candidate['email']} "
                f"({candidate['contact_type']}, unverified)"
            )

        if not candidates:
            print("No valid email candidates found.")

        output.append({
            "job_title": job.get("job_title"),
            "job_link": job.get("job_link"),
            "company": job.get("company"),
            "match_percentage": job.get("match_percentage"),
            "email_candidates": candidates,
        })

    Path(OUTPUT_FILE).parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=2, ensure_ascii=False)

    print("\nEmail contact matching completed.")
    print(f"Jobs processed: {len(output)}")
    print(f"Results saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
