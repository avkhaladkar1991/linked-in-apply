
import json
from pathlib import Path
from urllib.parse import quote_plus

INPUT_FILE = "data/shortlisted_jobs.json"
OUTPUT_FILE = "data/job_source_searches.json"


def clean_title(title):
    title = title.replace("🚀", "").replace("📢", "").replace("⚙️", "")
    title = title.replace("☁️", "")
    title = title.split(" - LinkedIn")[0]
    return title.strip()


def generate_searches(job):
    title = clean_title(job.get("title", ""))
    query = job.get("query", "")

    searches = [
        f'"{title}" site:linkedin.com/posts',
        f'"{title}" site:linkedin.com/jobs',
        f'"{title}" recruiter LinkedIn',
    ]

    if query:
        searches.append(query)

    return [
        {
            "query": search,
            "url": "https://www.google.com/search?q=" + quote_plus(search),
        }
        for search in searches
    ]


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        jobs = json.load(file)

    results = []

    for job in jobs:
        result = job.copy()
        result["source_searches"] = generate_searches(job)
        results.append(result)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    print(f"Generated searches for {len(results)} jobs.")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
