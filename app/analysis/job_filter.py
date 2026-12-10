from pathlib import Path
import json

from app.analysis.skill_matcher import (
    extract_resume_text,
    detect_skills,
    calculate_match,
    MATCH_THRESHOLD,
)
from app.discovery.job_search import discover_jobs
from app.analysis.job_validator import validate_job

OUTPUT_FILE = Path("data/shortlisted_jobs.json")
REVIEW_FILE = Path("data/jobs_for_review.json")


def filter_jobs():
    print("Loading resume and extracting skills...")
    resume_text = extract_resume_text()
    resume_skills = detect_skills(resume_text)
    print(f"Detected {len(resume_skills)} resume skills.")

    print("\nDiscovering jobs...")
    jobs = discover_jobs()
    print(f"Discovered {len(jobs)} jobs.")

    shortlisted = []
    review_jobs = []
    rejected_count = 0

    for job in jobs:
        validation = validate_job(job)
        status = validation.get("status")

        if status == "rejected":
            rejected_count += 1
            print(
                f"Rejected: {job.get('title', 'Unknown')} | "
                f"{validation.get('reason', 'Rejected')}"
            )
            continue

        if status == "review":
            review_entry = {
                **job,
                "validation_status": "review",
                "validation_reason": validation.get(
                    "reason", "Requires manual review"
                ),
            }
            review_jobs.append(review_entry)
            print(
                f"Manual review: {job.get('title', 'Unknown')} | "
                f"{validation.get('reason', 'Requires manual review')}"
            )
            continue

        if status != "accepted":
            review_entry = {
                **job,
                "validation_status": "review",
                "validation_reason": f"Unknown validation status: {status}",
            }
            review_jobs.append(review_entry)
            continue

        job_text = (
            job.get("title", "") + "\n" + job.get("description", "")
        )
        result = calculate_match(job_text, resume_skills)

        job["match_percentage"] = result["match_percentage"]
        job["matched_skills"] = result["matched_skills"]
        job["missing_skills"] = result["missing_skills"]
        job["job_skills"] = result["job_skills"]

        if result["match_percentage"] >= MATCH_THRESHOLD:
            shortlisted.append(job)

    OUTPUT_FILE.parent.mkdir(exist_ok=True, parents=True)
    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(shortlisted, file, indent=4, ensure_ascii=False)

    REVIEW_FILE.parent.mkdir(exist_ok=True, parents=True)
    with REVIEW_FILE.open("w", encoding="utf-8") as file:
        json.dump(review_jobs, file, indent=4, ensure_ascii=False)

    print("\n" + "=" * 60)
    print("JOB FILTERING SUMMARY")
    print("=" * 60)
    print(f"Total discovered jobs : {len(jobs)}")
    print(f"Rejected posts        : {rejected_count}")
    print(f"Manual review posts   : {len(review_jobs)}")
    print(f"Shortlisted jobs      : {len(shortlisted)}")
    print(f"Match threshold       : {MATCH_THRESHOLD}%")
    print(f"\nShortlist saved to: {OUTPUT_FILE}")
    print(f"Review jobs saved to: {REVIEW_FILE}")

    if shortlisted:
        print("\nSHORTLISTED JOBS")
        print("-" * 60)

        for index, job in enumerate(shortlisted, start=1):
            print(f"\n{index}. {job.get('title', 'Unknown')}")
            print(f"Match: {job['match_percentage']}%")
            print(f"Matched skills: {job['matched_skills']}")
            print(f"Missing skills: {job['missing_skills']}")
            print(f"Source: {job.get('source', 'N/A')}")

    return shortlisted


if __name__ == "__main__":
    filter_jobs()
