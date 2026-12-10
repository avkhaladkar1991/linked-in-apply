
import requests

from app.contacts import job_post_resolver as resolver


def test_rejects_non_http_scheme():
    assert resolver.validate_url("file:///etc/passwd") is False


def test_rejects_localhost():
    assert resolver.validate_url("http://localhost:8080") is False


def test_rejects_private_ip(monkeypatch):
    monkeypatch.setattr(
        resolver.socket,
        "getaddrinfo",
        lambda *args: [(None, None, None, None, ("192.168.1.10", 0))]
    )

    assert resolver.validate_url("https://example.com") is False


def test_accepts_public_ip(monkeypatch):
    monkeypatch.setattr(
        resolver.socket,
        "getaddrinfo",
        lambda *args: [(None, None, None, None, ("93.184.216.34", 0))]
    )

    assert resolver.validate_url("https://example.com") is True


def test_rejects_unsafe_redirect(monkeypatch):
    monkeypatch.setattr(
        resolver,
        "validate_url",
        lambda url: url.startswith("https://")
    )

    class FakeResponse:
        status_code = 302
        headers = {"Location": "http://127.0.0.1/"}

        def close(self):
            pass

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(resolver.requests, "Session", FakeSession)

    result = resolver.resolve_url("https://example.com")

    assert result["status"] == "unsafe_redirect"


def test_handles_request_failure(monkeypatch):
    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, *args, **kwargs):
            raise requests.ConnectionError("Mock connection failure")

    monkeypatch.setattr(resolver, "validate_url", lambda url: True)
    monkeypatch.setattr(resolver.requests, "Session", FakeSession)

    result = resolver.resolve_url("https://example.com")

    assert result["status"] == "request_failed"


def test_google_news_is_unresolved(monkeypatch):
    monkeypatch.setattr(resolver, "validate_url", lambda url: True)

    class FakeResponse:
        status_code = 200
        headers = {}

        def close(self):
            pass

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(resolver.requests, "Session", FakeSession)

    result = resolver.resolve_url(
        "https://news.google.com/rss/articles/test"
    )

    assert result["status"] == "unresolved"
    assert result["source_domain"] == "news.google.com"


def test_regular_external_source_is_resolved(monkeypatch):
    monkeypatch.setattr(resolver, "validate_url", lambda url: True)

    class FakeResponse:
        status_code = 200
        headers = {}

        def close(self):
            pass

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(resolver.requests, "Session", FakeSession)

    result = resolver.resolve_url("https://example.com/job")

    assert result["status"] == "resolved"
    assert result["source_domain"] == "example.com"
