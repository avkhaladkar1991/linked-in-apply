
import json
from pathlib import Path
from urllib.parse import quote_plus

INPUT_FILE = "data/contact_search_queries.json"
OUTPUT_FILE = "data/recruiter_search_links.json"


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        jobs = json.load(file)

    results = []

    for job in jobs:
        searches = []

        for query in job.get("contact_search_queries", []):
            searches.append({
                "query": query,
                "search_url": f"https://www.google.com/search?q={quote_plus(query)}"
            })

        results.append({
            "job_title": job.get("job_title"),
            "job_link": job.get("job_link"),
            "match_percentage": job.get("match_percentage"),
            "searches": searches
        })

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    print(f"Processed {len(results)} jobs.")
    print(f"Recruiter search links saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
