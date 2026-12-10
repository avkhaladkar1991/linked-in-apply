import json

from app import agent


def test_unapproved_jobs_are_blocked(monkeypatch, tmp_path):
    jobs = [
        {
            "title": "Hiring DevOps Engineer",
            "link": "https://news.google.com/rss/articles/example",
            "match_percentage": 100,
        }
    ]

    monkeypatch.setattr(agent, "filter_jobs", lambda: jobs)

    approval_file = tmp_path / "source_approvals.json"
    monkeypatch.setattr(agent, "SOURCE_APPROVALS_FILE", approval_file)

    assert agent.get_source_approved_jobs(jobs) == []


def test_only_explicitly_approved_jobs_proceed(monkeypatch, tmp_path):
    jobs = [
        {"title": "Approved DevOps Role", "link": "https://example.com/job/1"},
        {"title": "Unapproved DevOps Role", "link": "https://example.com/job/2"},
    ]

    approval_file = tmp_path / "source_approvals.json"
    approval_file.write_text(
        json.dumps({
            "https://example.com/job/1": {
                "approved": True,
                "verified_source_url": "https://example.com/job/1",
            },
            "https://example.com/job/2": {
                "approved": False,
            },
        })
    )

    monkeypatch.setattr(agent, "SOURCE_APPROVALS_FILE", approval_file)

    approved = agent.get_source_approved_jobs(jobs)

    assert len(approved) == 1
    assert approved[0]["title"] == "Approved DevOps Role"


def test_agent_stops_when_no_source_is_approved(monkeypatch, tmp_path):
    jobs = [
        {
            "title": "Hiring DevOps Engineer",
            "link": "https://news.google.com/rss/articles/example",
        }
    ]

    monkeypatch.setattr(agent, "filter_jobs", lambda: jobs)
    monkeypatch.setattr(
        agent,
        "SOURCE_APPROVALS_FILE",
        tmp_path / "source_approvals.json",
    )

    def should_not_run():
        raise AssertionError("Draft generation must be blocked")

    monkeypatch.setattr(agent, "generate_drafts", should_not_run)

    agent.run_agent()


def test_auto_approves_strict_company_domain_match(monkeypatch, tmp_path):
    jobs = [{
        "title": "Hiring Senior DevOps Engineer at Nearform",
        "link": "https://www.linkedin.com/posts/example",
        "match_percentage": 95,
    }]
    source_records = [{
        "original_job": {"link": jobs[0]["link"]},
        "extracted_details": {
            "company": "Nearform",
            "job_title": "Senior DevOps Engineer",
            "location": "Pune",
            "required_skills": ["AWS", "Terraform"],
        },
        "candidate_sources": [{
            "title": "Senior DevOps Engineer - Nearform",
            "url": "https://careers.nearform.com/jobs/123",
            "snippet": "Nearform Senior DevOps Engineer Pune AWS Terraform",
            "relevance_score": 0.95,
        }],
    }]

    approvals_file = tmp_path / "source_approvals.json"
    monkeypatch.setattr(agent, "SOURCE_APPROVALS_FILE", approvals_file)

    approved = agent.auto_approve_source_jobs(jobs, source_records)

    assert len(approved) == 1
    assert approved[0]["link"] == "https://careers.nearform.com/jobs/123"

    saved = json.loads(approvals_file.read_text())
    approval = saved[jobs[0]["link"]]
    assert approval["approved"] is True
    assert approval["approval_mode"] == "rule_based_auto_approval"


def test_auto_approval_rejects_third_party_job_boards(monkeypatch, tmp_path):
    jobs = [{
        "title": "Hiring Senior DevOps Engineer at Nearform",
        "link": "https://www.linkedin.com/posts/example",
    }]
    source_records = [{
        "original_job": {"link": jobs[0]["link"]},
        "extracted_details": {
            "company": "Nearform",
            "job_title": "Senior DevOps Engineer",
            "location": "Pune",
            "required_skills": ["AWS", "Terraform"],
        },
        "candidate_sources": [{
            "title": "Senior DevOps Engineer - Nearform",
            "url": "https://www.indeed.com/viewjob?jk=123",
            "snippet": "Nearform Senior DevOps Engineer Pune AWS Terraform",
            "relevance_score": 0.99,
        }],
    }]

    approvals_file = tmp_path / "source_approvals.json"
    monkeypatch.setattr(agent, "SOURCE_APPROVALS_FILE", approvals_file)

    approved = agent.auto_approve_source_jobs(jobs, source_records)

    assert approved == []
    assert json.loads(approvals_file.read_text()) == {}
