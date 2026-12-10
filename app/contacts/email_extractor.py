import json
import re
from pathlib import Path

INPUT_FILE = "data/public_search_results.json"
OUTPUT_FILE = "data/extracted_emails.json"

EMAIL_PATTERN = re.compile(
    r"(?<![A-Za-z0-9._%+-])"
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
    r"(?![A-Za-z0-9.-])"
)


def is_valid_email(email):
    if not isinstance(email, str):
        return False

    email = email.strip()

    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        return False

    local, domain = email.rsplit("@", 1)

    if len(local) > 64 or ".." in email:
        return False

    if domain.startswith(".") or domain.endswith("."):
        return False

    if any(not label or label.startswith("-") or label.endswith("-")
           for label in domain.split(".")):
        return False

    return True


def extract_emails_from_text(text):
    if not isinstance(text, str) or not text:
        return []

    found = []

    for match in EMAIL_PATTERN.findall(text):
        email = match.strip().lower()

        if is_valid_email(email):
            found.append(email)

    return found


def extract_emails_from_results(job):
    extracted = {}

    recruiter_groups = job.get("recruiter_search_results", [])

    if not isinstance(recruiter_groups, list):
        return []

    for group in recruiter_groups:
        if not isinstance(group, dict):
            continue

        search_results = group.get("search_results", [])

        if not isinstance(search_results, list):
            continue

        for result in search_results:
            if not isinstance(result, dict):
                continue

            title = result.get("title") or ""
            link = result.get("link") or result.get("url") or ""
            snippet = result.get("snippet") or ""

            text_to_scan = " ".join([title, link, snippet])

            for email in extract_emails_from_text(text_to_scan):
                source = {
                    "source_title": title,
                    "source_link": link,
                    "source_snippet": snippet,
                    "search_query": group.get("query"),
                }

                if email not in extracted:
                    extracted[email] = {
                        "email": email,
                        "sources": [],
                        "verification_status": "unverified",
                    }

                if source not in extracted[email]["sources"]:
                    extracted[email]["sources"].append(source)

    return list(extracted.values())


def main():
    input_path = Path(INPUT_FILE)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    with input_path.open("r", encoding="utf-8") as file:
        jobs = json.load(file)

    if not isinstance(jobs, list):
        raise ValueError("Expected a list of job search records.")

    output = []

    for index, job in enumerate(jobs, start=1):
        print(f"\n[{index}/{len(jobs)}] {job.get('job_title')}")

        emails = extract_emails_from_results(job)

        print(f"  Found {len(emails)} unique valid email(s)")

        for item in emails:
            print(
                f"  - {item['email']} "
                f"({len(item['sources'])} source(s), unverified)"
            )

        output.append({
            "job_title": job.get("job_title"),
            "job_link": job.get("job_link"),
            "company": job.get("company"),
            "match_percentage": job.get("match_percentage"),
            "emails": emails,
            "verification_status": "unverified",
        })

    Path(OUTPUT_FILE).parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=2, ensure_ascii=False)

    print("\nEmail extraction completed.")
    print(f"Jobs processed: {len(output)}")
    print(f"Results saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
