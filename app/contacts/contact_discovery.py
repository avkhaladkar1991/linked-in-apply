import json
import re
from pathlib import Path

INPUT_FILE = "data/approved_outreach.json"
OUTPUT_FILE = "data/contact_search_queries.json"


def clean_job_title(raw_title):
    title = raw_title.split(" - LinkedIn")[0].strip()

    # Remove emojis and common hiring prefixes
    title = re.sub(r"^[^\w]*", "", title)
    title = re.sub(r"(?i)^we['’]?re hiring\s*[|:!-]*\s*", "", title)
    title = re.sub(r"(?i)^we are hiring\s*[|:!-]*\s*", "", title)

    # Extract the section after a separator
    if "|" in title:
        title = title.split("|", 1)[-1].strip()

    # Remove description text after the role
    title = re.split(
        r"(?i)\s+(?:we are looking|we're looking|you'll join|what we're looking|what we are looking)",
        title
    )[0]

    # Remove trailing punctuation
    title = title.strip(" .!:-")

    return title.strip()


def generate_contact_queries(job):
    raw_title = job.get("job_title", job.get("title", "DevOps Engineer"))
    title_clean = clean_job_title(raw_title)
    skills = job.get("matched_skills", [])

    queries = [
        f'"{title_clean}" recruiter LinkedIn',
        f'"{title_clean}" hiring manager LinkedIn',
        f'"{title_clean}" talent acquisition',
    ]

    if skills:
        top_skills = " ".join(skills[:4])
        queries.append(f'"{title_clean}" {top_skills} recruiter')

    return queries


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        approved = json.load(file)

    results = []

    for job in approved:
        results.append({
            "job_title": clean_job_title(job.get("job_title", job.get("title", "DevOps Engineer"))),
            "job_link": job.get("job_link", job.get("link")),
            "match_percentage": job.get("match_percentage"),
            "contact_search_queries": generate_contact_queries(job),
        })

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=2, ensure_ascii=False)

    print(f"Processed {len(results)} approved jobs.")
    print(f"Contact search queries saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()