
import json
import os
import re
import requests
from pathlib import Path

INPUT_FILE = "data/contact_search_queries.json"
OUTPUT_FILE = "data/public_search_results.json"

SERPAPI_URL = "https://serpapi.com/search.json"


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


def extract_company_name(job_title):
    # Example: Senior DevOps Engineers at Nearform
    match = re.search(
        r"\bat\s+([A-Za-z0-9][A-Za-z0-9&.-]*)",
        job_title,
        re.IGNORECASE,
    )

    if match:
        return match.group(1).strip()

    return None


def extract_recruiter_name(job_title):
    # Used only if a name is already identifiable in the job title.
    return None


def generate_email_queries(company, recruiter_name=None):

    queries = []

    if company:
        queries.extend([
            f'"{company}" recruiter email',
            f'"{company}" talent acquisition email',
            f'"{company}" hiring recruiter contact',
        ])

    if recruiter_name and company:
        queries.extend([
            f'"{recruiter_name}" "{company}" email',
        ])

    return queries


def main():

    api_key = os.getenv("SERPAPI_KEY")

    if not api_key:
        raise RuntimeError("SERPAPI_KEY is missing.")

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        jobs = json.load(file)

    output = []

    total_jobs = len(jobs)
    query_count = 0

    for index, job in enumerate(jobs, start=1):

        job_results = []

        existing_queries = job.get(
            "contact_search_queries", []
        )

        job_title = job.get("job_title", "")

        company = extract_company_name(job_title)

        recruiter_name = extract_recruiter_name(job_title)

        email_queries = generate_email_queries(
            company,
            recruiter_name,
        )

        # Combine existing queries and email discovery queries.
        all_queries = list(dict.fromkeys(
            existing_queries + email_queries
        ))

        print(f"\n[{index}/{total_jobs}] {job_title}")

        print(f"Company detected: {company or 'Unknown'}")

        for query in all_queries:

            query_count += 1

            print(
                f"  Searching ({query_count}): {query}"
            )

            try:

                results = search_web(query, api_key)

                job_results.append({
                    "query": query,
                    "search_results": results,
                })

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
            "recruiter_search_results": job_results,
        })

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            indent=2,
            ensure_ascii=False,
        )

    print("\nRecruiter and email search completed.")
    print(f"Jobs processed: {len(output)}")
    print(f"Queries executed: {query_count}")
    print(f"Results saved: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
