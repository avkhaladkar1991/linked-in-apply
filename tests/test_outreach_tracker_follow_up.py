import json

from app.contacts import outreach_tracker


def test_follow_up_sent_record_updates_tracker_idempotently():
    tracker = [{
        "job_link": "https://example.com/job/1",
        "follow_up_status": "Scheduled",
        "follow_up_date": "2026-12-01",
        "follow_up_history": [],
    }]
    record = {
        "draft_id": "followup-1",
        "job_link": "https://example.com/job/1",
        "recruiter_email": "person@example.com",
        "sent_at": "2026-12-04T10:00:00",
        "sent": True,
    }
    outreach_tracker.apply_follow_up_sent_records(tracker, [record])
    outreach_tracker.apply_follow_up_sent_records(tracker, [record])
    assert tracker[0]["follow_up_status"] == "Sent"
    assert tracker[0]["follow_up_date"] == ""
    assert tracker[0]["follow_up_count"] == 1
    assert len(tracker[0]["follow_up_history"]) == 1


def test_tracker_normalize_rejects_bad_records():
    try:
        outreach_tracker.normalize_list([{"job_link": "x"}, "bad"])
    except ValueError:
        pass
    else:
        raise AssertionError("Expected invalid record list to be rejected")


def test_build_tracker_fails_closed_on_corrupt_source(monkeypatch, tmp_path):
    approved = tmp_path / "approved.json"
    sent = tmp_path / "sent.json"
    linkedin = tmp_path / "linkedin.json"
    tracker = tmp_path / "tracker.json"
    followups = tmp_path / "followups.json"
    approved.write_text("{broken", encoding="utf-8")
    for path in (sent, linkedin, tracker, followups):
        path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(outreach_tracker, "APPROVED_FILE", approved)
    monkeypatch.setattr(outreach_tracker, "SENT_LOG_FILE", sent)
    monkeypatch.setattr(outreach_tracker, "LINKEDIN_QUEUE_FILE", linkedin)
    monkeypatch.setattr(outreach_tracker, "TRACKER_FILE", tracker)
    monkeypatch.setattr(outreach_tracker, "FOLLOW_UP_SENT_LOG_FILE", followups)
    try:
        outreach_tracker.build_tracker()
    except ValueError:
        pass
    else:
        raise AssertionError("Expected corrupt source to stop tracker rebuild")
    assert tracker.read_text(encoding="utf-8") == "[]"


def test_tracker_accepts_linkedin_profile_from_controller(monkeypatch, tmp_path):
    approved = tmp_path / "approved.json"
    sent = tmp_path / "sent.json"
    linkedin = tmp_path / "linkedin.json"
    tracker = tmp_path / "tracker.json"
    followups = tmp_path / "followups.json"

    job_link = "https://example.com/linkedin-test-job"
    profile_url = "https://linkedin.com/in/test-recruiter"

    approved.write_text("[]", encoding="utf-8")
    sent.write_text("[]", encoding="utf-8")
    linkedin.write_text(json.dumps([{
        "job_title": "Senior DevOps Engineer",
        "job_link": job_link,
        "linkedin_profile": profile_url,
        "recruiter_name": "Test Recruiter",
        "status": "pending_manual_review",
    }]), encoding="utf-8")
    tracker.write_text("[]", encoding="utf-8")
    followups.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(outreach_tracker, "APPROVED_FILE", approved)
    monkeypatch.setattr(outreach_tracker, "SENT_LOG_FILE", sent)
    monkeypatch.setattr(outreach_tracker, "LINKEDIN_QUEUE_FILE", linkedin)
    monkeypatch.setattr(outreach_tracker, "TRACKER_FILE", tracker)
    monkeypatch.setattr(outreach_tracker, "FOLLOW_UP_SENT_LOG_FILE", followups)

    outreach_tracker.build_tracker()

    result = json.loads(tracker.read_text(encoding="utf-8"))

    assert len(result) == 1
    assert result[0]["outreach_status"] == "LinkedIn handoff prepared"
    assert result[0]["contacts"][0]["linkedin_url"] == profile_url
    assert result[0]["contacts"][0]["status"] == "Manual outreach pending"
