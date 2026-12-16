
import argparse
import json
import os
import requests

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

INPUT_FILE = "data/contact_search_queries.json"
OUTPUT_FILE = "data/public_search_results.json"

SERPAPI_URL = "https://serpapi.com/search.json"
MAX_QUERIES_PER_JOB = 2


def search_web(query, api_key):
    params = {
        "engine": "google",
        "q": query,
        "api_key": api_key,
        "gl": "in",
        "hl": "en",
    }

    response = requests.get(
        SERPAPI_URL,
        params=params,
        timeout=30,
    )
    response.raise_for_status()

    data = response.json()
    results = []

    for item in data.get("organic_results", []):
        results.append({
            "title": item.get("title"),
            "link": item.get("link"),
            "snippet": item.get("snippet"),
        })

    return results



def generate_queries(job):
    company = job.get("company")
    recruiter_name = job.get("recruiter_name")
    recruiter_email = job.get("recruiter_email")
    job_title = job.get("job_title")
    job_link = job.get("job_link")

    # Normalize missing or placeholder values.
    invalid_values = {"", "unknown", "none", "null", "n/a"}

    def valid(value):
        return (
            isinstance(value, str)
            and value.strip().lower() not in invalid_values
        )

    company = company.strip() if valid(company) else None
    recruiter_name = (
        recruiter_name.strip() if valid(recruiter_name) else None
    )
    recruiter_email = (
        recruiter_email.strip() if valid(recruiter_email) else None
    )

    queries = []

    # Verify an existing email candidate.
    if recruiter_email:
        if company:
            queries.append(f'"{recruiter_email}" "{company}"')
        else:
            queries.append(f'"{recruiter_email}"')

    # Search for a recruiter when no email is available.
    if not recruiter_email:
        if recruiter_name and company:
            queries.append(
                f'"{recruiter_name}" "{company}" recruiter email'
            )

        if company and valid(job_title):
            queries.append(
                f'"{company}" "{job_title}" recruiter email'
            )

        # Use the original post as a fallback search reference.
        if not queries and valid(job_link):
            queries.append(f'"{job_link}" recruiter contact email')

    # Retain existing useful queries, excluding placeholders.
    for query in job.get("contact_search_queries", []):
        if not isinstance(query, str):
            continue

        if any(value in query.lower() for value in invalid_values):
            continue

        if query not in queries:
            queries.append(query)

    return list(dict.fromkeys(queries))[:MAX_QUERIES_PER_JOB]


def main(execute=False):
    api_key = os.getenv("SERPAPI_KEY")

    if execute and not api_key:
        raise RuntimeError("SERPAPI_KEY is missing.")

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        jobs = json.load(file)

    output = []
    total_queries = 0

    for index, job in enumerate(jobs, start=1):
        queries = generate_queries(job)
        total_queries += len(queries)

        company = job.get("company") or "Unknown"
        recruiter_email = job.get("recruiter_email")

        print(f"\n[{index}/{len(jobs)}] {job.get('job_title')}")
        print(f"Company: {company}")
        print(f"Recruiter email candidate: {recruiter_email or 'Not available'}")

        job_results = []

        for query in queries:
            print(f"  Query: {query}")

            if not execute:
                continue

            try:
                results = search_web(query, api_key)

                job_results.append({
                    "query": query,
                    "search_results": results,
                })

                print(f"  Results: {len(results)}")

            except Exception as error:
                print(f"  Search failed: {error}")

                job_results.append({
                    "query": query,
                    "search_results": [],
                    "error": str(error),
                })

        output.append({
            "job_title": job.get("job_title"),
            "job_link": job.get("job_link"),
            "match_percentage": job.get("match_percentage"),
            "company": company,
            "recruiter_name": job.get("recruiter_name"),
            "recruiter_email": recruiter_email,
            "recruiter_linkedin": job.get("recruiter_linkedin"),
            "email_verification_status": (
                "unverified" if recruiter_email else "not_found"
            ),
            "recruiter_search_results": job_results,
        })

    print("\n" + "=" * 55)
    print("PUBLIC CONTACT SEARCH SUMMARY")
    print("=" * 55)
    print(f"Jobs processed: {len(jobs)}")
    print(f"Queries planned: {total_queries}")

    if not execute:
        print("\nDRY RUN: No SerpAPI requests were made.")
        print("Run with --execute to perform the searches.")
        return

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(output, file, indent=2, ensure_ascii=False)

    print(f"Results saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Execute SerpAPI searches. Without this flag, runs in dry-run mode.",
    )

    args = parser.parse_args()
    main(execute=args.execute)
