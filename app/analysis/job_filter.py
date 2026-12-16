import json
from pathlib import Path
from app.analysis.skill_matcher import extract_resume_text, detect_skills, calculate_skill_match, MATCH_THRESHOLD
from app.analysis.job_validator import validate_job

PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"
INPUT_FILE = DATA_DIR / "linkedin_enriched_jobs.json"
OUTPUT_FILE = DATA_DIR / "shortlisted_jobs.json"
REVIEW_FILE = DATA_DIR / "jobs_for_review.json"


def filter_jobs():
    print("Loading resume and extracting skills...")
    resume_skills = detect_skills(extract_resume_text())
    print(f"Detected {len(resume_skills)} resume skills.")
    if not INPUT_FILE.exists():
        print(f"Enriched jobs file not found: {INPUT_FILE}. Run discovery and LinkedIn extraction first.")
        return []
    with INPUT_FILE.open(encoding="utf-8") as f:
        jobs = json.load(f)
    if not isinstance(jobs, list):
        print("Invalid enriched jobs file: expected a JSON list.")
        return []
    shortlisted, review_jobs = [], []
    rejected_count = 0
    print(f"Loaded {len(jobs)} LinkedIn-enriched jobs.")
    for job in jobs:
        validation = validate_job(job)
        status = validation.get("status")
        if status == "rejected":
            rejected_count += 1
            print(f"Rejected: {job.get('title', 'Unknown')} | {validation.get('reason', 'Rejected')}")
            continue
        if status != "accepted":
            review_jobs.append({**job, "validation_status": "review", "validation_reason": validation.get("reason", f"Unknown validation status: {status}")})
            continue
        description = job.get("page_description") or job.get("description") or ""
        result = calculate_skill_match(f"{job.get('title', '')}\n{description}", resume_skills)
        job.update({
            "match_percentage": result["match_percentage"],
            "matched_skills": result["matched_skills"],
            "missing_skills": result["missing_skills"],
            "job_skills": result["job_skills"],
            "optional_skills": result["optional_skills"],
        })
        if not result["evidence_sufficient"]:
            review_jobs.append({**job, "validation_status": "review", "validation_reason": result["reason"]})
        elif result["match_percentage"] >= MATCH_THRESHOLD:
            shortlisted.append(job)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(shortlisted, indent=4, ensure_ascii=False), encoding="utf-8")
    REVIEW_FILE.write_text(json.dumps(review_jobs, indent=4, ensure_ascii=False), encoding="utf-8")
    print("\n" + "=" * 60 + "\nJOB FILTERING SUMMARY\n" + "=" * 60)
    print(f"Total enriched jobs   : {len(jobs)}")
    print(f"Rejected posts        : {rejected_count}")
    print(f"Manual review posts   : {len(review_jobs)}")
    print(f"Shortlisted jobs      : {len(shortlisted)}")
    print(f"Match threshold       : {MATCH_THRESHOLD}%")
    print(f"Shortlist saved to: {OUTPUT_FILE}\nReview jobs saved to: {REVIEW_FILE}")
    for i, job in enumerate(shortlisted, 1):
        print(f"\n{i}. {job.get('title', 'Unknown')} | Match: {job['match_percentage']}%")
        print(f"Matched: {job['matched_skills']} | Missing: {job['missing_skills']}")
    return shortlisted


if __name__ == "__main__":
    filter_jobs()
