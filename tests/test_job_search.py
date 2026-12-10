
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest

from app.discovery import job_search


def make_rss_item(title, link, published):
    return f"""
    <item>
        <title>{title}</title>
        <link>{link}</link>
        <pubDate>{format_datetime(published)}</pubDate>
        <description>Hiring DevOps Engineer</description>
    </item>
    """


def test_is_recent_accepts_post_within_ten_days():
    published = datetime.now(timezone.utc) - timedelta(days=2)

    assert job_search.is_recent(format_datetime(published)) is True


def test_is_recent_rejects_post_older_than_fifteen_days():
    published = datetime.now(timezone.utc) - timedelta(days=16)

    assert job_search.is_recent(format_datetime(published)) is False


def test_is_recent_rejects_invalid_date():
    assert job_search.is_recent("invalid-date") is False


def test_search_jobs_removes_old_posts_and_sorts_newest_first(monkeypatch):
    now = datetime.now(timezone.utc)

    rss = f"""<?xml version="1.0"?>
    <rss><channel>
        {make_rss_item("Older job", "https://example.com/older", now - timedelta(days=5))}
        {make_rss_item("Newest job", "https://example.com/newest", now - timedelta(days=1))}
        {make_rss_item("Stale job", "https://example.com/stale", now - timedelta(days=16))}
    </channel></rss>
    """

    class MockResponse:
        content = rss.encode("utf-8")
        status_code = 200
        headers = {}

        def raise_for_status(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(
        job_search.requests,
        "get",
        lambda *args, **kwargs: MockResponse()
    )

    jobs = job_search.search_jobs("DevOps hiring")

    assert [job["title"] for job in jobs] == [
        "Newest job",
        "Older job"
    ]


def test_search_jobs_extracts_publisher_metadata(monkeypatch):
    now = datetime.now(timezone.utc)

    rss = f"""<?xml version="1.0"?>
    <rss>
        <channel>
            <item>
                <title>LinkedIn DevOps Hiring</title>
                <link>https://news.google.com/rss/articles/test</link>
                <pubDate>{format_datetime(now - timedelta(days=1))}</pubDate>
                <description>Hiring DevOps Engineer</description>
                <source url="https://www.linkedin.com">LinkedIn</source>
            </item>
        </channel>
    </rss>
    """

    class MockResponse:
        content = rss.encode("utf-8")
        status_code = 200
        headers = {}

        def raise_for_status(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(
        job_search.requests,
        "get",
        lambda *args, **kwargs: MockResponse()
    )

    jobs = job_search.search_jobs("DevOps hiring")

    assert len(jobs) == 1
    assert jobs[0]["source_name"] == "LinkedIn"
    assert jobs[0]["source_url"] == "https://www.linkedin.com"


def test_discover_jobs_deduplicates_links_and_sorts_newest_first(monkeypatch):
    now = datetime.now(timezone.utc)

    def make_job(title, link, days_old):
        return {
            "title": title,
            "link": link,
            "pubDate": format_datetime(now - timedelta(days=days_old)),
            "description": "Hiring DevOps Engineer",
            "query": "test",
        }

    query_results = [
        [
            make_job("Older job", "https://example.com/older", 5),
            make_job("Duplicate old title", "https://example.com/shared", 4),
        ],
        [
            make_job("Newest job", "https://example.com/newest", 1),
            make_job("Duplicate newer title", "https://example.com/shared", 2),
        ],
    ]

    monkeypatch.setattr(
        job_search,
        "SEARCH_QUERIES",
        ["query-1", "query-2"]
    )

    monkeypatch.setattr(
        job_search,
        "search_jobs",
        lambda query: query_results[0] if query == "query-1" else query_results[1],
    )

    jobs = job_search.discover_jobs()

    assert [job["title"] for job in jobs] == [
        "Newest job",
        "Duplicate newer title",
        "Older job",
    ]

    assert len({job["link"] for job in jobs}) == len(jobs)


def test_search_jobs_retries_after_429(monkeypatch):
    now = datetime.now(timezone.utc)

    rss = f"""<?xml version="1.0"?>
    <rss><channel>
        <item>
            <title>DevOps Engineer</title>
            <link>https://example.com/job</link>
            <pubDate>{format_datetime(now - timedelta(days=1))}</pubDate>
            <description>Hiring DevOps Engineer</description>
        </item>
    </channel></rss>
    """

    class MockResponse:
        content = rss.encode("utf-8")
        headers = {}

        def __init__(self, status_code):
            self.status_code = status_code

        def raise_for_status(self):
            if self.status_code == 429:
                raise job_search.requests.HTTPError("429 Too Many Requests")

        def close(self):
            pass

    responses = [MockResponse(429), MockResponse(200)]
    calls = []

    def mock_get(*args, **kwargs):
        calls.append(1)
        return responses.pop(0)

    monkeypatch.setattr(job_search.requests, "get", mock_get)
    monkeypatch.setattr(job_search.time, "sleep", lambda _: None)

    jobs = job_search.search_jobs("DevOps hiring")

    assert len(calls) == 2
    assert len(jobs) == 1
    assert jobs[0]["title"] == "DevOps Engineer"


def test_search_jobs_stops_after_max_retries(monkeypatch):
    class MockResponse:
        status_code = 429
        headers = {}
        content = b""

        def raise_for_status(self):
            raise job_search.requests.HTTPError("429 Too Many Requests")

        def close(self):
            pass

    calls = []

    def mock_get(*args, **kwargs):
        calls.append(1)
        return MockResponse()

    monkeypatch.setattr(job_search.requests, "get", mock_get)
    monkeypatch.setattr(job_search.time, "sleep", lambda _: None)

    with pytest.raises(job_search.requests.HTTPError):
        job_search.search_jobs("DevOps hiring")

    assert len(calls) == job_search.MAX_RETRIES
