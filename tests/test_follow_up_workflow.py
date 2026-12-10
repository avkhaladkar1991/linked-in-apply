import json
from datetime import date, timedelta

import pytest

from app.gmail import follow_up_generator as generator
from app.gmail.follow_up_controller import already_sent, extract_subject_body
from app.contacts.follow_up_manager import get_due_follow_ups


def test_due_follow_up_is_detected():
    job = {
        "job_title": "Senior DevOps Engineer",
        "follow_up_date": date.today().isoformat(),
        "reply_status": "No reply recorded",
        "follow_up_status": "Scheduled",
        "outreach_status": "Email sent",
    }
    assert generator.find_due_jobs([job]) == [job]


def test_future_follow_up_is_not_due():
    job = {
        "follow_up_date": (date.today() + timedelta(days=3)).isoformat(),
        "reply_status": "No reply recorded",
        "follow_up_status": "Scheduled",
        "outreach_status": "Email sent",
    }
    assert generator.find_due_jobs([job]) == []


def test_reply_received_cancels_follow_up():
    job = {
        "follow_up_date": date.today().isoformat(),
        "reply_status": "Reply received",
        "follow_up_status": "Scheduled",
        "outreach_status": "Email sent",
    }
    assert generator.find_due_jobs([job]) == []


def test_follow_up_requires_successful_initial_email():
    job = {
        "follow_up_date": date.today().isoformat(),
        "reply_status": "No reply recorded",
        "follow_up_status": "Scheduled",
        "outreach_status": "LinkedIn handoff prepared",
    }
    assert generator.find_due_jobs([job]) == []


def test_completed_follow_up_is_not_due():
    job = {
        "follow_up_date": date.today().isoformat(),
        "reply_status": "No reply recorded",
        "follow_up_status": "Completed",
        "outreach_status": "Email sent",
    }
    assert generator.find_due_jobs([job]) == []


def test_already_sent_follow_up_is_not_due():
    job = {
        "follow_up_date": date.today().isoformat(),
        "reply_status": "No reply recorded",
        "follow_up_status": "Sent",
        "outreach_status": "Email sent",
    }
    assert generator.find_due_jobs([job]) == []


def test_duplicate_draft_id_is_detected():
    assert already_sent(
        {"draft_id": "followup-123"},
        [{"draft_id": "followup-123", "sent": True}],
    )


def test_duplicate_job_and_email_are_detected_case_insensitively():
    draft = {
        "job_link": "https://example.com/job/123",
        "recruiter_email": "Recruiter@example.com",
    }
    sent_log = [{
        "job_link": "https://example.com/job/123",
        "recruiter_email": "recruiter@example.com",
        "sent": True,
    }]
    assert already_sent(draft, sent_log)


def test_blank_job_and_email_do_not_match_every_sent_record():
    assert not already_sent(
        {"job_link": "", "recruiter_email": ""},
        [{"job_link": "", "recruiter_email": "", "sent": True}],
    )


def test_subject_and_body_are_extracted():
    text = "SUBJECT: Follow-up on DevOps role\n\nBODY:\nHello,\nJust following up."
    subject, body = extract_subject_body(text)
    assert subject == "Follow-up on DevOps role"
    assert body == "Hello,\nJust following up."


def test_manager_due_logic_excludes_sent_and_non_email_outreach():
    today = date.today()
    jobs = [
        {"follow_up_date": today.isoformat(), "outreach_status": "Email sent",
         "follow_up_status": "Scheduled"},
        {"follow_up_date": today.isoformat(), "outreach_status": "Email sent",
         "follow_up_status": "Sent"},
        {"follow_up_date": today.isoformat(), "outreach_status": "LinkedIn handoff prepared",
         "follow_up_status": "Scheduled"},
    ]
    assert get_due_follow_ups(jobs, today=today) == [jobs[0]]


def test_corrupt_generator_input_fails_closed(monkeypatch, tmp_path):
    tracker = tmp_path / "tracker.json"
    approved = tmp_path / "approved.json"
    drafts = tmp_path / "drafts.json"
    sent = tmp_path / "sent.json"
    tracker.write_text("{broken", encoding="utf-8")
    approved.write_text("[]", encoding="utf-8")
    drafts.write_text("[]", encoding="utf-8")
    sent.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(generator, "TRACKER_FILE", tracker)
    monkeypatch.setattr(generator, "APPROVED_FILE", approved)
    monkeypatch.setattr(generator, "FOLLOW_UP_DRAFTS_FILE", drafts)
    monkeypatch.setattr(generator, "FOLLOW_UP_SENT_LOG", sent)
    generator.main()
    assert drafts.read_text(encoding="utf-8") == "[]"


def test_stable_draft_id_is_repeatable():
    first = generator.make_draft_id("https://example.com/job", "A@EXAMPLE.COM", "2026-12-10")
    second = generator.make_draft_id("https://example.com/job", "a@example.com", "2026-12-10")
    assert first == second
