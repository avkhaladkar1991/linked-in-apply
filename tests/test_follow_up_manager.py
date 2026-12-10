import json
from datetime import date, timedelta

from app.contacts import follow_up_manager


def test_schedule_requires_confirmed_initial_email(monkeypatch, tmp_path, capsys):
    tracker_file = tmp_path / "tracker.json"
    monkeypatch.setattr(follow_up_manager, "TRACKER_FILE", tracker_file)
    tracker = [{"job_title": "DevOps", "outreach_status": "LinkedIn handoff prepared"}]
    inputs = iter(["1", (date.today() + timedelta(days=2)).isoformat()])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_manager.set_follow_up_date(tracker)
    assert "follow_up_date" not in tracker[0]
    assert not tracker_file.exists()


def test_schedule_rejects_today(monkeypatch, tmp_path):
    tracker_file = tmp_path / "tracker.json"
    monkeypatch.setattr(follow_up_manager, "TRACKER_FILE", tracker_file)
    tracker = [{"job_title": "DevOps", "outreach_status": "Email sent"}]
    inputs = iter(["1", date.today().isoformat()])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_manager.set_follow_up_date(tracker)
    assert "follow_up_date" not in tracker[0]


def test_schedule_accepts_future_date(monkeypatch, tmp_path):
    tracker_file = tmp_path / "tracker.json"
    monkeypatch.setattr(follow_up_manager, "TRACKER_FILE", tracker_file)
    tracker = [{
        "job_title": "DevOps",
        "outreach_status": "Email sent",
        "reply_status": "No reply recorded",
        "follow_up_status": "Not scheduled",
    }]
    future = (date.today() + timedelta(days=2)).isoformat()
    inputs = iter(["1", future])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    follow_up_manager.set_follow_up_date(tracker)
    saved = json.loads(tracker_file.read_text(encoding="utf-8"))
    assert saved[0]["follow_up_date"] == future
    assert saved[0]["follow_up_status"] == "Scheduled"


def test_corrupt_tracker_fails_closed(monkeypatch, tmp_path):
    tracker_file = tmp_path / "tracker.json"
    tracker_file.write_text("{broken", encoding="utf-8")
    monkeypatch.setattr(follow_up_manager, "TRACKER_FILE", tracker_file)
    try:
        follow_up_manager.load_tracker()
    except ValueError:
        pass
    else:
        raise AssertionError("Expected corrupt tracker to raise ValueError")
