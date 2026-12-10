import json
import re
from pathlib import Path
from urllib.parse import urlparse, urlunparse

INPUT_FILE = "data/approved_outreach.json"
SEARCH_FILE = "data/public_search_results.json"
OUTPUT_FILE = "data/recruiter_details_enriched.json"

RECRUITER_KEYWORDS = [
    "recruiter",
    "talent acquisition",
    "talent and people",
    "recruiting",
    "hiring manager",
    "technical recruiter",
    "talent partner",
]

NON_PERSON_KEYWORDS = [
    "hiring",
    "jobs",
    "careers",
    "job opening",
    "job post",
    "company page",
    "recruitment agency",
    "recruitment team",
    "talent acquisition team",
    "post",
]

LINKEDIN_PROFILE_HOSTS = {
    "linkedin.com",
    "www.linkedin.com",
}


def normalize_title(text):
    if not isinstance(text, str):
        return ""

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        text.lower(),
    ).strip()


def normalize_url(url):
    if not isinstance(url, str) or not url.strip():
        return ""

    try:
        parsed = urlparse(url.strip())

        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return ""

        host = parsed.hostname.lower().removeprefix("www.")
        path = parsed.path.rstrip("/")

        return urlunparse((
            "https",
            host,
            path,
            "",
            "",
            "",
        ))

    except (ValueError, TypeError):
        return ""


def load_json(file_path):
    path = Path(file_path)

    if not path.exists():
        print(f"File not found: {file_path}")
        return []

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(f"Expected a list in {file_path}")

    return data


def is_recruiter_result(result):
    title = result.get("title") or ""
    snippet = result.get("snippet") or ""

    text = f"{title} {snippet}".lower()

    return any(
        keyword in text
        for keyword in RECRUITER_KEYWORDS
    )


def is_linkedin_profile(url):
    try:
        parsed = urlparse(url)

        host = (parsed.hostname or "").lower()
        path_parts = [
            part for part in parsed.path.split("/") if part
        ]

        return (
            host in LINKEDIN_PROFILE_HOSTS
            and len(path_parts) >= 2
            and path_parts[0].lower() == "in"
        )

    except (ValueError, TypeError):
        return False


def extract_person_name(title):
    if not isinstance(title, str):
        return None

    title = title.strip()

    if not title or any(
        keyword in title.lower()
        for keyword in NON_PERSON_KEYWORDS
    ):
        return None

    separators = [" - ", " · ", " | "]

    for separator in separators:
        if separator not in title:
            continue

        name = title.split(separator, 1)[0].strip()

        words = name.split()

        if not 2 <= len(words) <= 4:
            continue

        # Avoid accepting a job title or organization as a person's name.
        if any(
            keyword in name.lower()
            for keyword in NON_PERSON_KEYWORDS
        ):
            continue

        if not all(
            re.fullmatch(r"[A-Za-z][A-Za-z'.-]*", word)
            for word in words
        ):
            continue

        return name

    return None


def extract_candidates(recruiter_search_groups):
    candidates = []
    seen_urls = set()

    for group in recruiter_search_groups:
        if not isinstance(group, dict):
            continue

        query = group.get("query", "")
        results = group.get("search_results", [])

        if not isinstance(results, list):
            continue

        for result in results:
            if not isinstance(result, dict):
                continue

            title = result.get("title") or ""
            snippet = result.get("snippet") or ""
            link = result.get("link") or result.get("url") or ""

            if not is_recruiter_result(result):
                continue

            # Only accept LinkedIn personal profile URLs.
            if not is_linkedin_profile(link):
                continue

            name = extract_person_name(title)

            if not name:
                continue

            normalized_url = normalize_url(link)

            if not normalized_url or normalized_url in seen_urls:
                continue

            seen_urls.add(normalized_url)

            candidates.append({
                "name": name,
                "profile_url": link,
                "snippet": snippet,
                "search_query": query,
                "source_title": title,
                "verification_status": "unverified",
            })

    return candidates


def match_search_record(job, search_data):
    job_link = normalize_url(job.get("job_link", ""))

    if job_link:
        exact_matches = [
            item for item in search_data
            if normalize_url(item.get("job_link", "")) == job_link
        ]

        if len(exact_matches) == 1:
            return exact_matches[0]

        # Ambiguous exact matches are not safe to use.
        if len(exact_matches) > 1:
            return None

    approved_title = normalize_title(job.get("job_title", ""))

    if not approved_title:
        return None

    title_matches = [
        item for item in search_data
        if normalize_title(item.get("job_title", "")) == approved_title
    ]

    if len(title_matches) == 1:
        return title_matches[0]

    return None


def main():
    approved_jobs = load_json(INPUT_FILE)
    search_data = load_json(SEARCH_FILE)

    if not approved_jobs:
        print("No approved jobs found.")
        return

    enriched_jobs = []

    for index, job in enumerate(approved_jobs, start=1):
        job_title = job.get("job_title", "")

        print(f"\n[{index}/{len(approved_jobs)}] Processing: {job_title}")

        matching_search = match_search_record(job, search_data)

        if not matching_search:
            print("No unique matching search record found.")

            enriched_jobs.append({
                **job,
                "potential_contacts": [],
            })

            continue

        recruiter_search_groups = (
            matching_search.get("recruiter_search_results") or []
        )

        potential_contacts = extract_candidates(
            recruiter_search_groups
        )

        print(f"Potential contacts found: {len(potential_contacts)}")

        enriched_jobs.append({
            **job,
            "potential_contacts": potential_contacts,
        })

        for contact in potential_contacts:
            print(f"  Name: {contact['name']}")
            print(f"  Profile: {contact['profile_url']}")
            print("  Verification: unverified")

    Path(OUTPUT_FILE).parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            enriched_jobs,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print("\nRecruiter enrichment completed.")
    print(f"Jobs processed: {len(enriched_jobs)}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
