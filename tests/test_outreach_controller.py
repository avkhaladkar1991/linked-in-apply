from email.utils import formatdate
from app.gmail.outreach_controller import (
    has_explicit_linkedin_dm_invitation,
)


def test_explicit_dm_invitation_detected():
    record = {
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Hiring DevOps engineers - DM me on LinkedIn",
                        "snippet": "Interested candidates can message me.",
                    }
                ]
            }
        ]
    }

    assert has_explicit_linkedin_dm_invitation(record) is True


def test_generic_hiring_post_not_detected():
    record = {
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Hiring Senior DevOps Engineers",
                        "snippet": "Apply through our careers portal.",
                    }
                ]
            }
        ]
    }

    assert has_explicit_linkedin_dm_invitation(record) is False


def test_no_search_results_returns_false():
    assert has_explicit_linkedin_dm_invitation(None) is False


def test_linkedin_profile_alone_not_an_invitation():
    record = {
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Recruiter profile",
                        "snippet": "Talent acquisition professional.",
                    }
                ]
            }
        ]
    }

    assert has_explicit_linkedin_dm_invitation(record) is False


import app.gmail.outreach_controller as controller


def run_mock_controller(monkeypatch, job, email_job=None, enriched_job=None,
                       public_search_job=None, existing_queue=None, existing_sent_log=None,
                       inputs=None, send_email_error=None, approved_jobs=None,
                       resume_exists=True, fail_sent_log_save=False,
                       existing_uncertainty_log=None, dry_run=False):
    data = {
        controller.APPROVED_FILE: approved_jobs if approved_jobs is not None else [job],
        controller.CONTACT_FILE: enriched_job if isinstance(enriched_job, list) else ([enriched_job] if enriched_job else []),
        controller.EMAIL_CANDIDATES_FILE: email_job if isinstance(email_job, list) else ([email_job] if email_job else []),
        controller.SENT_LOG_FILE: existing_sent_log or [],
        controller.DELIVERY_UNCERTAINTY_FILE: existing_uncertainty_log or [],
        controller.LINKEDIN_QUEUE_FILE: existing_queue or [],
        "data/public_search_results.json": public_search_job if isinstance(public_search_job, list) else ([public_search_job] if public_search_job else []),
    }

    saved = {}
    sent_emails = []

    # Existing tests simulate an approved send; dry-run tests opt in explicitly.
    monkeypatch.setattr(controller, "OUTREACH_DRY_RUN", dry_run)

    monkeypatch.setattr(
        controller, "load_json",
        lambda path, default=None: data.get(str(path), default if default is not None else [])
    )

    def mock_save_json(path, value):
        if fail_sent_log_save and str(path) == controller.SENT_LOG_FILE:
            raise OSError("Simulated sent-log disk write failure")

        saved[str(path)] = value

    monkeypatch.setattr(
        controller, "save_json", mock_save_json
    )

    monkeypatch.setattr(
        controller.Path, "is_file",
        lambda self: resume_exists
    )

    email_errors = (
        iter(send_email_error)
        if isinstance(send_email_error, (list, tuple))
        else None
    )

    def mock_send_email(**kwargs):
        error = (
            next(email_errors, None)
            if email_errors is not None
            else send_email_error
        )

        if error:
            raise error

        sent_emails.append(kwargs)

    monkeypatch.setattr(
        controller, "send_email", mock_send_email
    )

    input_values = iter(inputs or ["0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda prompt="": next(input_values)
    )

    controller.main()

    return saved, sent_emails


def test_invalid_email_draft_does_not_block_linkedin(monkeypatch):
    job = {
        "job_title": "Senior DevOps Engineer",
        "job_link": "https://example.com/job/1",
        "email_draft": "Invalid draft",
    }

    enriched = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "potential_contacts": [
            {
                "name": "Recruiter One",
                "profile_url": "https://linkedin.com/in/recruiter-one",
            }
        ],
    }

    search = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Hiring DevOps - DM me",
                        "snippet": "Candidates can DM me.",
                    }
                ]
            }
        ],
    }

    saved, sent = run_mock_controller(
        monkeypatch, job, enriched, enriched, search
    )

    queue = saved.get(controller.LINKEDIN_QUEUE_FILE, [])

    assert len(queue) == 1
    assert queue[0]["status"] == "pending_manual_review"
    assert sent == []


def test_email_candidates_do_not_block_linkedin(monkeypatch):
    job = {
        "job_title": "DevOps Engineer",
        "job_link": "https://example.com/job/2",
        "email_draft": "Subject: DevOps opportunity\n\nHello, interested.",
    }

    email_job = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "email_candidates": [
            {
                "email": "recruiter@example.com",
                "source_title": "Recruiter",
            }
        ],
    }

    enriched = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "potential_contacts": [
            {
                "name": "Recruiter Two",
                "profile_url": "https://linkedin.com/in/recruiter-two",
            }
        ],
    }

    search = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "DM me on LinkedIn",
                        "snippet": "Hiring DevOps engineers.",
                    }
                ]
            }
        ],
    }

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job,
        enriched,
        search,
        inputs=["0"],
    )

    queue = saved.get(controller.LINKEDIN_QUEUE_FILE, [])

    assert len(queue) == 1
    assert queue[0]["status"] == "pending_manual_review"
    assert sent == []


def test_no_invitation_does_not_queue_linkedin(monkeypatch):
    job = {
        "job_title": "DevOps Engineer",
        "job_link": "https://example.com/job/3",
        "email_draft": "Invalid draft",
    }

    enriched = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "potential_contacts": [
            {
                "name": "Recruiter Three",
                "profile_url": "https://linkedin.com/in/recruiter-three",
            }
        ],
    }

    search = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Hiring DevOps Engineer",
                        "snippet": "Apply through our website.",
                    }
                ]
            }
        ],
    }

    saved, sent = run_mock_controller(
        monkeypatch, job, enriched, enriched, search
    )

    queue = saved.get(controller.LINKEDIN_QUEUE_FILE, [])

    assert queue == []
    assert sent == []


def test_existing_linkedin_queue_entry_not_duplicated(monkeypatch):
    job = {
        "job_title": "DevOps Engineer",
        "job_link": "https://example.com/job/4",
        "email_draft": "Invalid draft",
    }

    profile = "https://linkedin.com/in/recruiter-four"

    enriched = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "potential_contacts": [
            {
                "name": "Recruiter Four",
                "profile_url": profile,
            }
        ],
    }

    search = {
        "job_link": job["job_link"],
        "job_title": job["job_title"],
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "DM me on LinkedIn",
                        "snippet": "Hiring DevOps engineers.",
                    }
                ]
            }
        ],
    }

    existing = [
        {
            "job_link": job["job_link"],
            "linkedin_profile": profile,
            "status": "pending_manual_review",
        }
    ]

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        enriched_job=enriched,
        public_search_job=search,
        existing_queue=existing,
    )

    queue = saved.get(controller.LINKEDIN_QUEUE_FILE, [])

    assert len(queue) == 1
    assert queue[0]["linkedin_profile"] == profile
    assert sent == []


def make_email_test_data(job_number):
    job = {
        "job_title": "Senior DevOps Engineer",
        "job_link": f"https://example.com/email-job/{job_number}",
        "rss_published_at": formatdate(usegmt=True),
        "email_draft": (
            "Subject: DevOps opportunity\n\n"
            "Hello,\n\nI would like to discuss this opportunity."
        ),
    }

    email_job = {
        "job_title": job["job_title"],
        "job_link": job["job_link"],
        "email_candidates": [
            {
                "email": "recruiter@example.com",
                "source_title": "Recruiter",
                "contact_type": "recruiter",
                "verification_status": "verified",
            }
        ],
    }

    return job, email_job


def test_selecting_zero_skips_email(monkeypatch):
    job, email_job = make_email_test_data(10)

    saved, sent = run_mock_controller(
        monkeypatch, job, email_job=email_job, inputs=["0"]
    )

    assert sent == []
    assert saved[controller.SENT_LOG_FILE] == []


def test_rejecting_email_confirmation_does_not_send(monkeypatch):
    job, email_job = make_email_test_data(11)

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        inputs=["1", "no"],
    )

    assert sent == []
    assert saved[controller.SENT_LOG_FILE] == []


def test_approving_email_calls_mock_sender(monkeypatch):
    job, email_job = make_email_test_data(12)

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        inputs=["1", "yes"],
    )

    assert len(sent) == 1
    assert sent[0]["to_email"] == "recruiter@example.com"
    assert sent[0]["subject"] == "DevOps opportunity"
    assert "resume_path" in sent[0]


def test_invalid_recipient_selection_does_not_send(monkeypatch):
    job, email_job = make_email_test_data(13)

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        inputs=["99"],
    )

    assert sent == []
    assert saved[controller.SENT_LOG_FILE] == []


def test_successful_mock_send_updates_sent_log(monkeypatch):
    job, email_job = make_email_test_data(14)

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        inputs=["1", "yes"],
    )

    sent_log = saved[controller.SENT_LOG_FILE]

    assert len(sent) == 1
    assert len(sent_log) == 1
    assert sent_log[0]["job_link"] == job["job_link"]
    assert sent_log[0]["email"] == "recruiter@example.com"
    assert sent_log[0]["sent"] is True


def test_previously_contacted_job_is_skipped(monkeypatch):
    job, email_job = make_email_test_data(15)

    previous_log = [
        {
            "job_link": job["job_link"],
            "email": "recruiter@example.com",
            "sent": True,
        }
    ]

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        existing_sent_log=previous_log,
        inputs=["1", "yes"],
    )

    assert sent == []
    assert saved[controller.SENT_LOG_FILE] == previous_log


def test_email_failure_does_not_block_linkedin(monkeypatch):
    job, email_job = make_email_test_data(16)

    enriched = {
        "job_title": job["job_title"],
        "job_link": job["job_link"],
        "potential_contacts": [
            {
                "name": "Recruiter Six",
                "profile_url": "https://linkedin.com/in/recruiter-six",
            }
        ],
    }

    search = {
        "job_title": job["job_title"],
        "job_link": job["job_link"],
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Hiring DevOps engineers - DM me",
                        "snippet": "Send me a DM on LinkedIn.",
                    }
                ]
            }
        ],
    }

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        enriched_job=enriched,
        public_search_job=search,
        inputs=["1", "yes"],
        send_email_error=RuntimeError("Simulated Gmail SMTP failure"),
    )

    queue = saved[controller.LINKEDIN_QUEUE_FILE]
    sent_log = saved[controller.SENT_LOG_FILE]

    assert sent == []
    assert sent_log == []
    assert len(queue) == 1
    assert queue[0]["status"] == "pending_manual_review"


def test_multiple_jobs_process_independently(monkeypatch):
    jobs = [
        {
            "job_title": "Senior DevOps Engineer at Alpha",
            "job_link": "https://example.com/job/alpha",
            "rss_published_at": formatdate(usegmt=True),
            "email_draft": "Subject: Alpha role\n\nHello, interested.",
        },
        {
            "job_title": "DevOps Engineer at Beta",
            "job_link": "https://example.com/job/beta",
            "rss_published_at": formatdate(usegmt=True),
            "email_draft": "Subject: Beta role\n\nHello, interested.",
        },
        {
            "job_title": "Platform Engineer at Gamma",
            "job_link": "https://example.com/job/gamma",
            "email_draft": "Invalid draft",
        },
    ]

    email_jobs = [
        {
            "job_title": jobs[0]["job_title"],
            "job_link": jobs[0]["job_link"],
            "email_candidates": [
                {"email": "alpha@example.com", "source_title": "Alpha Recruiter", "verification_status": "verified"}
            ],
        },
        {
            "job_title": jobs[1]["job_title"],
            "job_link": jobs[1]["job_link"],
            "email_candidates": [
                {"email": "beta@example.com", "source_title": "Beta Recruiter", "verification_status": "verified"}
            ],
        },
    ]

    enriched_jobs = [
        {
            "job_title": job["job_title"],
            "job_link": job["job_link"],
            "potential_contacts": [
                {
                    "name": f"{name} Recruiter",
                    "profile_url": f"https://linkedin.com/in/{name.lower()}-recruiter",
                }
            ],
        }
        for job, name in zip(jobs, ["Alpha", "Beta", "Gamma"])
    ]

    search_jobs = [
        {
            "job_title": jobs[1]["job_title"],
            "job_link": jobs[1]["job_link"],
            "recruiter_search_results": [
                {
                    "search_results": [
                        {"title": "Hiring DevOps - DM me", "snippet": "Message me on LinkedIn."}
                    ]
                }
            ],
        },
        {
            "job_title": jobs[2]["job_title"],
            "job_link": jobs[2]["job_link"],
            "recruiter_search_results": [
                {
                    "search_results": [
                        {"title": "Hiring Platform Engineer - DM me", "snippet": "Send me a DM."}
                    ]
                }
            ],
        },
    ]

    saved, sent = run_mock_controller(
        monkeypatch,
        jobs[0],
        email_job=email_jobs,
        enriched_job=enriched_jobs,
        public_search_job=search_jobs,
        approved_jobs=jobs,
        inputs=["1", "yes", "1", "yes"],
        send_email_error=[
            None,
            RuntimeError("Simulated Beta SMTP failure"),
        ],
    )

    sent_log = saved[controller.SENT_LOG_FILE]
    queue = saved[controller.LINKEDIN_QUEUE_FILE]

    assert len(sent) == 1
    assert sent[0]["to_email"] == "alpha@example.com"

    assert len(sent_log) == 1
    assert sent_log[0]["job_link"] == jobs[0]["job_link"]
    assert sent_log[0]["sent"] is True

    assert len(queue) == 2
    assert {item["job_link"] for item in queue} == {
        jobs[1]["job_link"],
        jobs[2]["job_link"],
    }
    assert all(
        item["status"] == "pending_manual_review"
        for item in queue
    )


def test_cloudnova_fictional_job_end_to_end(monkeypatch):
    import json
    from pathlib import Path

    fixture_path = Path("tests/fixtures/cloudnova_job.json")
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))

    jobs = fixture["approved_jobs"]
    jobs[0]["rss_published_at"] = formatdate(usegmt=True)

    saved, sent = run_mock_controller(
        monkeypatch,
        job=jobs[0],
        approved_jobs=jobs,
        email_job=fixture["email_jobs"],
        enriched_job=fixture["enriched_jobs"],
        public_search_job=fixture["public_search_jobs"],
        inputs=["1", "yes"],
    )

    sent_log = saved[controller.SENT_LOG_FILE]
    linkedin_queue = saved[controller.LINKEDIN_QUEUE_FILE]

    assert len(sent) == 1
    assert sent[0]["to_email"] == "alex.morgan@example.com"

    assert len(sent_log) == 1
    assert sent_log[0]["job_link"] == jobs[0]["job_link"]
    assert sent_log[0]["sent"] is True

    assert len(linkedin_queue) == 1
    assert linkedin_queue[0]["job_link"] == jobs[0]["job_link"]
    assert linkedin_queue[0]["status"] == "pending_manual_review"



def test_missing_resume_stops_outreach(monkeypatch, capsys):
    job, email_job = make_email_test_data(17)

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        inputs=["1", "yes"],
        resume_exists=False,
    )

    output = capsys.readouterr().out

    assert "Resume not found" in output
    assert sent == []
    assert saved == {}


def test_invalid_email_candidate_is_rejected_but_linkedin_continues(monkeypatch):
    job = {
        "job_title": "Senior DevOps Engineer",
        "job_link": "https://example.com/job/invalid-email",
        "email_draft": "Subject: DevOps opportunity\n\nHello, interested.",
    }

    email_job = {
        "job_link": job["job_link"],
        "email_candidates": [
            {"email": "invalid-email-address"},
            {"email": "recruiter@invalid"},
        ],
    }

    enriched = {
        "job_link": job["job_link"],
        "potential_contacts": [
            {
                "name": "Test Recruiter",
                "profile_url": "https://linkedin.com/in/test-recruiter",
            }
        ],
    }

    search = {
        "job_link": job["job_link"],
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Hiring DevOps - DM me on LinkedIn",
                        "snippet": "Message me directly on LinkedIn.",
                    }
                ]
            }
        ],
    }

    saved, sent = run_mock_controller(
        monkeypatch,
        job=job,
        email_job=email_job,
        enriched_job=enriched,
        public_search_job=search,
    )

    queue = saved[controller.LINKEDIN_QUEUE_FILE]

    assert sent == []
    assert len(queue) == 1
    assert queue[0]["status"] == "pending_manual_review"


def test_invalid_email_in_recruiter_enrichment_is_rejected(monkeypatch):
    job = {
        "job_title": "DevOps Engineer",
        "job_link": "https://example.com/job/invalid-enrichment-email",
        "email_draft": "Subject: DevOps opportunity\n\nHello, interested.",
    }

    enriched = {
        "job_link": job["job_link"],
        "potential_contacts": [
            {
                "name": "Test Recruiter",
                "email": "not-an-email",
                "snippet": "Contact: invalid@@example.com",
                "profile_url": "https://linkedin.com/in/test-recruiter",
            }
        ],
    }

    saved, sent = run_mock_controller(
        monkeypatch,
        job=job,
        enriched_job=enriched,
    )

    assert sent == []
    assert saved[controller.LINKEDIN_QUEUE_FILE] == []


def test_duplicate_recruiter_emails_are_processed_once():
    from app.gmail.outreach_controller import build_email_contacts

    job_link = "https://example.com/job/duplicate-email"

    email_job = {
        "job_link": job_link,
        "email_candidates": [
            {
                "email": "Recruiter@Example.com",
                "source_title": "Recruiter One",
            },
            {
                "email": "recruiter@example.com",
                "source_title": "Recruiter Duplicate",
            },
        ],
    }

    enriched_job = {
        "job_link": job_link,
        "potential_contacts": [
            {
                "name": "Recruiter One",
                "email": "recruiter@example.com",
            }
        ],
    }

    contacts = build_email_contacts(email_job, enriched_job)

    assert len(contacts) == 1
    assert contacts[0]["email"] == "recruiter@example.com"


def test_find_job_record_prefers_exact_job_link_when_titles_match():
    records = [
        {
            "job_title": "Senior DevOps Engineer",
            "job_link": "https://company-a.com/job/123",
            "recruiter": "Recruiter A",
        },
        {
            "job_title": "Senior DevOps Engineer",
            "job_link": "https://company-b.com/job/456",
            "recruiter": "Recruiter B",
        },
    ]

    result = controller.find_job_record(
        records,
        "https://company-b.com/job/456",
        "Senior DevOps Engineer",
    )

    assert result["recruiter"] == "Recruiter B"


def test_ambiguous_job_title_without_exact_link_returns_none():
    records = [
        {
            "job_title": "Senior DevOps Engineer",
            "job_link": "https://company-a.com/job/123",
        },
        {
            "job_title": "Senior DevOps Engineer",
            "job_link": "https://company-b.com/job/456",
        },
    ]

    result = controller.find_job_record(
        records,
        "https://unknown-company.com/job/789",
        "Senior DevOps Engineer",
    )

    assert result is None


def test_malformed_json_file_raises_clear_error(tmp_path):
    import pytest

    malformed_file = tmp_path / "malformed.json"
    malformed_file.write_text(
        '{"job_title": "Senior DevOps Engineer"',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid JSON"):
        controller.load_json(malformed_file)


def test_no_approved_jobs_stops_controller_safely(monkeypatch, capsys):
    job = {
        "job_title": "Senior DevOps Engineer",
        "job_link": "https://example.com/job/empty",
    }

    saved, sent = run_mock_controller(
        monkeypatch,
        job=job,
        approved_jobs=[],
    )

    output = capsys.readouterr().out

    assert "No approved jobs found." in output
    assert sent == []
    assert saved == {}


def test_missing_json_file_returns_default_safely(tmp_path):
    missing_file = tmp_path / "missing.json"

    result_with_default = controller.load_json(
        missing_file,
        {"jobs": []},
    )

    result_without_default = controller.load_json(missing_file)

    assert result_with_default == {"jobs": []}
    assert result_without_default == []


def test_duplicate_prevention_across_two_controller_runs(monkeypatch):
    job, email_job = make_email_test_data(99)

    enriched = {
        "job_title": job["job_title"],
        "job_link": job["job_link"],
        "potential_contacts": [
            {
                "name": "Test Recruiter",
                "profile_url": "https://linkedin.com/in/test-recruiter-99",
            }
        ],
    }

    search = {
        "job_title": job["job_title"],
        "job_link": job["job_link"],
        "recruiter_search_results": [
            {
                "search_results": [
                    {
                        "title": "Hiring DevOps - DM me on LinkedIn",
                        "snippet": "Message me directly on LinkedIn.",
                    }
                ]
            }
        ],
    }

    # First run: email succeeds and LinkedIn message is queued.
    first_saved, first_sent = run_mock_controller(
        monkeypatch,
        job=job,
        email_job=email_job,
        enriched_job=enriched,
        public_search_job=search,
        inputs=["1", "yes"],
    )

    assert len(first_sent) == 1
    assert len(first_saved[controller.SENT_LOG_FILE]) == 1
    assert len(first_saved[controller.LINKEDIN_QUEUE_FILE]) == 1

    # Second run: reuse the saved logs and queue from the first run.
    second_saved, second_sent = run_mock_controller(
        monkeypatch,
        job=job,
        email_job=email_job,
        enriched_job=enriched,
        public_search_job=search,
        existing_sent_log=first_saved[controller.SENT_LOG_FILE],
        existing_queue=first_saved[controller.LINKEDIN_QUEUE_FILE],
    )

    assert second_sent == []
    assert len(second_saved[controller.SENT_LOG_FILE]) == 1
    assert len(second_saved[controller.LINKEDIN_QUEUE_FILE]) == 1


def test_unverified_email_statuses_are_blocked(monkeypatch):
    unsafe_statuses = [
        "unverified",
        "not_verified",
        "test",
        "",
        None,
    ]

    for index, status in enumerate(unsafe_statuses, start=100):
        job, email_job = make_email_test_data(index)
        candidate = email_job["email_candidates"][0]

        if status is None:
            candidate.pop("verification_status")
        else:
            candidate["verification_status"] = status

        saved, sent = run_mock_controller(
            monkeypatch,
            job,
            email_job=email_job,
            inputs=["1", "yes"],
        )

        assert sent == [], f"Unsafe status was allowed: {status!r}"
        assert saved[controller.SENT_LOG_FILE] == []


def test_rss_publication_date_validation():
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime

    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)

    def rss_date(value):
        return format_datetime(value, usegmt=True)

    assert controller.is_recent_rss_publication(
        rss_date(now - timedelta(days=2)), now=now
    )
    assert controller.is_recent_rss_publication(
        rss_date(now - timedelta(days=15)), now=now
    )
    assert not controller.is_recent_rss_publication(
        rss_date(now - timedelta(days=15, seconds=1)), now=now
    )
    assert not controller.is_recent_rss_publication(
        rss_date(now + timedelta(seconds=1)), now=now
    )
    assert not controller.is_recent_rss_publication("invalid-date", now=now)
    assert not controller.is_recent_rss_publication(None, now=now)
    assert not controller.is_recent_rss_publication("", now=now)


def test_smtp_success_sent_log_failure_records_delivery_unknown(monkeypatch):
    job, email_job = make_email_test_data(901)

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        inputs=["1", "yes"],
        fail_sent_log_save=True,
    )

    assert len(sent) == 1
    assert controller.SENT_LOG_FILE not in saved

    uncertainty_log = saved[controller.DELIVERY_UNCERTAINTY_FILE]
    assert len(uncertainty_log) == 1
    assert uncertainty_log[0]["delivery_status"] == "unknown"
    assert uncertainty_log[0]["email"] == "recruiter@example.com"

    # Second run: an uncertain delivery must block automatic resending.
    second_saved, second_sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        existing_uncertainty_log=uncertainty_log,
    )

    assert second_sent == []


def test_dry_run_never_calls_sender_or_records_email(monkeypatch):
    job, email_job = make_email_test_data(902)

    saved, sent = run_mock_controller(
        monkeypatch,
        job,
        email_job=email_job,
        inputs=["1", "yes"],
        dry_run=True,
    )

    assert sent == []
    assert controller.SENT_LOG_FILE not in saved
    assert controller.DELIVERY_UNCERTAINTY_FILE not in saved


def test_cloudnova_end_to_end_dry_run(monkeypatch):
    import json
    from pathlib import Path

    fixture_path = Path("tests/fixtures/cloudnova_job.json")
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))

    jobs = fixture["approved_jobs"]
    jobs[0]["rss_published_at"] = formatdate(usegmt=True)

    saved, sent = run_mock_controller(
        monkeypatch,
        job=jobs[0],
        approved_jobs=jobs,
        email_job=fixture["email_jobs"],
        enriched_job=fixture["enriched_jobs"],
        public_search_job=fixture["public_search_jobs"],
        inputs=["1", "yes"],
        dry_run=True,
    )

    assert sent == []
    assert controller.SENT_LOG_FILE not in saved
    assert controller.DELIVERY_UNCERTAINTY_FILE not in saved
    assert controller.LINKEDIN_QUEUE_FILE not in saved
