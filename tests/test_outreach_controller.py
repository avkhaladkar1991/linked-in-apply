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
                       public_search_job=None, existing_queue=None,
                       inputs=None):
    data = {
        controller.APPROVED_FILE: [job],
        controller.CONTACT_FILE: [enriched_job] if enriched_job else [],
        controller.EMAIL_CANDIDATES_FILE: [email_job] if email_job else [],
        controller.SENT_LOG_FILE: [],
        controller.LINKEDIN_QUEUE_FILE: existing_queue or [],
        "data/public_search_results.json":
            [public_search_job] if public_search_job else [],
    }

    saved = {}
    sent_emails = []

    monkeypatch.setattr(
        controller, "load_json",
        lambda path, default=None: data.get(str(path), default if default is not None else [])
    )

    monkeypatch.setattr(
        controller, "save_json",
        lambda path, value: saved.update({str(path): value})
    )

    monkeypatch.setattr(
        controller.Path, "is_file",
        lambda self: True
    )

    monkeypatch.setattr(
        controller, "send_email",
        lambda **kwargs: sent_emails.append(kwargs)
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
