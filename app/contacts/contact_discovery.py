import json
from pathlib import Path

SHORTLIST_FILE = Path("data/shortlisted_jobs.json")
DETAILS_FILE = Path("data/extracted_job_details.json")
OUTPUT_FILE = Path("data/contact_search_queries.json")


def load_json(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    with path.open(encoding="utf-8") as f:
        return json.load(f)


def main():
    shortlisted = load_json(SHORTLIST_FILE)
    extracted = load_json(DETAILS_FILE)

    if len(shortlisted) != len(extracted):
        print(
            "WARNING: Different record counts:",
            len(shortlisted), len(extracted)
        )

    results = []

    for index, job in enumerate(shortlisted):
        details = (
            extracted[index].get("extracted_details", {})
            if index < len(extracted) else {}
        )

        company = details.get("company")
        title = details.get("job_title") or job.get("job_title")
        recruiter_name = details.get("recruiter_name")
        recruiter_email = details.get("recruiter_email")
        recruiter_linkedin = details.get("recruiter_linkedin")
        original_url = (
            details.get("original_job_url")
            or job.get("link")
            or job.get("job_link")
        )

        skills = (
            job.get("matched_skills")
            or details.get("required_skills", [])
        )

        queries = []

        if company:
            queries.extend([
                f'"{company}" "{title}" recruiter',
                f'"{company}" talent acquisition',
                f'"{company}" hiring manager',
            ])

        if recruiter_name and company:
            queries.append(
                f'"{recruiter_name}" "{company}" email'
            )

        results.append({
            "job_title": title,
            "company": company,
            "job_link": original_url,
            "match_percentage": job.get("match_percentage"),
            "matched_skills": skills,
            "recruiter_name": recruiter_name,
            "recruiter_email": recruiter_email,
            "recruiter_linkedin": recruiter_linkedin,
            "contact_search_queries": list(dict.fromkeys(queries)),
            "contact_status": (
                "email_candidate_available"
                if recruiter_email else
                "recruiter_search_required"
            ),
            "verification_status": "unverified"
        })

    OUTPUT_FILE.parent.mkdir(exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print("\nContact discovery completed.")
    print("Shortlisted jobs:", len(shortlisted))
    print("Jobs processed:", len(results))
    print(
        "Jobs with recruiter email candidates:",
        sum(bool(j["recruiter_email"]) for j in results)
    )
    print(
        "Jobs requiring recruiter search:",
        sum(not j["recruiter_email"] for j in results)
    )
    print("Saved:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
