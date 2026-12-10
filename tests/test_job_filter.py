import json

from app.analysis.job_validator import validate_job
from app.analysis import job_filter


def test_valid_job_is_accepted():
    job = {
        "title": "Hiring Senior DevOps Engineer",
        "description": "Apply now for this Kubernetes and Terraform role."
    }

    assert validate_job(job)["status"] == "accepted"


def test_educational_post_is_rejected():
    job = {
        "title": "Kubernetes Tutorial",
        "description": "A guide to mastering Kubernetes."
    }

    assert validate_job(job)["status"] == "rejected"


def test_promotional_post_is_rejected():
    job = {
        "title": "DevOps Jobs",
        "description": "Follow me for daily job updates."
    }

    assert validate_job(job)["status"] == "rejected"


def test_unclear_vacancy_is_marked_for_review():
    job = {
        "title": "DevOps Industry Trends",
        "description": "An article about cloud infrastructure."
    }

    assert validate_job(job)["status"] == "review"


def test_review_jobs_are_not_shortlisted(monkeypatch, tmp_path):
    jobs = [
        {
            "title": "DevOps Industry Trends",
            "description": "An article about cloud infrastructure."
        },
        {
            "title": "Hiring Senior DevOps Engineer",
            "description": "Apply for this Kubernetes role."
        }
    ]

    monkeypatch.setattr(job_filter, "discover_jobs", lambda: jobs)
    monkeypatch.setattr(job_filter, "extract_resume_text", lambda: "Kubernetes")
    monkeypatch.setattr(job_filter, "detect_skills", lambda text: {"kubernetes"})
    monkeypatch.setattr(
        job_filter,
        "calculate_match",
        lambda text, skills: {
            "match_percentage": 100,
            "matched_skills": ["kubernetes"],
            "missing_skills": [],
            "job_skills": ["kubernetes"],
        }
    )

    output_file = tmp_path / "shortlisted_jobs.json"
    monkeypatch.setattr(job_filter, "OUTPUT_FILE", output_file)

    shortlisted = job_filter.filter_jobs()

    assert len(shortlisted) == 1
    assert shortlisted[0]["title"] == "Hiring Senior DevOps Engineer"

    saved_jobs = json.loads(output_file.read_text())
    assert len(saved_jobs) == 1


def test_rejected_jobs_are_not_shortlisted(monkeypatch, tmp_path):
    jobs = [
        {
            "title": "Kubernetes Tutorial",
            "description": "Mastering Kubernetes."
        }
    ]

    monkeypatch.setattr(job_filter, "discover_jobs", lambda: jobs)
    monkeypatch.setattr(job_filter, "extract_resume_text", lambda: "Kubernetes")
    monkeypatch.setattr(job_filter, "detect_skills", lambda text: {"kubernetes"})

    output_file = tmp_path / "shortlisted_jobs.json"
    monkeypatch.setattr(job_filter, "OUTPUT_FILE", output_file)

    shortlisted = job_filter.filter_jobs()

    assert shortlisted == []
    assert json.loads(output_file.read_text()) == []
