import json

from app.gmail import follow_up_controller


def _draft(draft_id="followup-test", link="https://example.com/jobs/123"):
    return {
        "draft_id": draft_id,
        "job_title": "Senior DevOps Engineer",
        "company": "Example Company",
        "job_link": link,
        "recruiter_email": "recruiter@example.com",
        "draft": "SUBJECT: Following up\n\nBODY:\nHello, just following up.",
        "status": "pending_review",
        "approved": False,
        "sent": False,
    }


def _setup(monkeypatch, tmp_path, draft, sent_content="[]"):
    drafts_file = tmp_path / "follow_up_drafts.json"
    sent_log_file = tmp_path / "follow_up_sent_log.json"
    drafts_file.write_text(json.dumps([draft]), encoding="utf-8")
    sent_log_file.write_text(sent_content, encoding="utf-8")
    monkeypatch.setattr(follow_up_controller, "DRAFTS_FILE", drafts_file)
    monkeypatch.setattr(follow_up_controller, "FOLLOW_UP_SENT_LOG", sent_log_file)
    return drafts_file, sent_log_file


def test_corrupted_sent_log_blocks_follow_up_email(monkeypatch, tmp_path):
    drafts_file, _ = _setup(monkeypatch, tmp_path, _draft(), "{invalid json")
    send_calls = []
    monkeypatch.setattr(follow_up_controller, "send_email", lambda **kwargs: send_calls.append(kwargs))
    inputs = iter(["1", "1", "SEND"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_controller.main()
    assert send_calls == []
    saved = json.loads(drafts_file.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "pending_review"
    assert saved[0]["sent"] is False


def test_failed_email_send_keeps_draft_pending(monkeypatch, tmp_path):
    drafts_file, sent_file = _setup(monkeypatch, tmp_path, _draft())
    def failing_send_email(**kwargs):
        raise RuntimeError("Simulated SMTP failure")
    monkeypatch.setattr(follow_up_controller, "send_email", failing_send_email)
    inputs = iter(["1", "1", "SEND", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_controller.main()
    saved = json.loads(drafts_file.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "pending_review"
    assert saved[0]["sent"] is False
    assert saved[0]["approved"] is False
    assert json.loads(sent_file.read_text(encoding="utf-8")) == []


def test_successful_mocked_send_updates_draft_and_sent_log(monkeypatch, tmp_path):
    drafts_file, sent_file = _setup(monkeypatch, tmp_path, _draft())
    calls = []
    monkeypatch.setattr(follow_up_controller, "send_email", lambda **kwargs: calls.append(kwargs))
    inputs = iter(["1", "1", "SEND", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_controller.main()
    saved_drafts = json.loads(drafts_file.read_text(encoding="utf-8"))
    saved_log = json.loads(sent_file.read_text(encoding="utf-8"))
    assert len(calls) == 1
    assert calls[0]["to_email"] == "recruiter@example.com"
    assert calls[0]["subject"] == "Following up"
    assert calls[0]["body"] == "Hello, just following up."
    assert calls[0]["resume_path"] is None
    assert saved_drafts[0]["status"] == "sent"
    assert saved_drafts[0]["approved"] is True
    assert saved_drafts[0]["sent"] is True
    assert len(saved_log) == 1
    assert saved_log[0]["draft_id"] == "followup-test"
    assert saved_log[0]["type"] == "follow_up"
    assert saved_log[0]["sent"] is True


def test_successful_send_updates_tracker(monkeypatch, tmp_path):
    drafts_file, sent_file = _setup(monkeypatch, tmp_path, _draft())
    tracker_file = tmp_path / "outreach_tracker.json"
    tracker_file.write_text(json.dumps([{
        "job_link": "https://example.com/jobs/123",
        "outreach_status": "Email sent",
        "follow_up_date": "2026-12-01",
        "follow_up_status": "Scheduled",
        "follow_up_history": [],
    }]), encoding="utf-8")
    monkeypatch.setattr(follow_up_controller, "TRACKER_FILE", tracker_file)
    monkeypatch.setattr(follow_up_controller, "send_email", lambda **kwargs: None)
    inputs = iter(["1", "1", "SEND", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_controller.main()
    tracker = json.loads(tracker_file.read_text(encoding="utf-8"))
    assert tracker[0]["follow_up_status"] == "Sent"
    assert tracker[0]["follow_up_date"] == ""
    assert tracker[0]["follow_up_count"] == 1
    assert len(tracker[0]["follow_up_history"]) == 1


def test_duplicate_sent_follow_up_is_blocked(monkeypatch, tmp_path):
    draft = _draft()
    sent_record = {
        "draft_id": draft["draft_id"],
        "job_link": draft["job_link"],
        "recruiter_email": draft["recruiter_email"],
        "sent": True,
    }
    drafts_file, _ = _setup(monkeypatch, tmp_path, draft, json.dumps([sent_record]))
    calls = []
    monkeypatch.setattr(follow_up_controller, "send_email", lambda **kwargs: calls.append(kwargs))
    inputs = iter(["1", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_controller.main()
    assert calls == []
    saved = json.loads(drafts_file.read_text(encoding="utf-8"))
    assert saved[0]["status"] == "duplicate_blocked"
