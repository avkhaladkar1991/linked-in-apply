
import json
import ipaddress
import requests
import socket

from pathlib import Path
from urllib.parse import urlparse, urljoin

INPUT_FILE = "data/shortlisted_jobs.json"
OUTPUT_FILE = "data/resolved_jobs.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; JobSourceResolver/1.0)"
}

MAX_REDIRECTS = 6
UNVERIFIED_DOMAINS = {
    "news.google.com",
}


def validate_url(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        hostname = parsed.hostname.lower()

        if hostname == "localhost" or hostname.endswith(".localhost"):
            return False

        try:
            addresses = socket.getaddrinfo(hostname, None)

            if not addresses:
                return False

            for address in addresses:
                ip = ipaddress.ip_address(address[4][0])

                if not ip.is_global:
                    return False

        except (socket.gaierror, ValueError):
            return False

        return True

    except (ValueError, TypeError):
        return False


def resolve_url(url):
    if not validate_url(url):
        return {
            "url": url,
            "status": "invalid_url",
            "http_status": None,
            "source_domain": None,
        }

    try:
        with requests.Session() as session:
            current_url = url

            for _ in range(MAX_REDIRECTS):
                response = session.get(
                    current_url,
                    headers=HEADERS,
                    timeout=15,
                    allow_redirects=False,
                    stream=True,
                )

                status_code = response.status_code

                if status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location")
                    response.close()

                    if not location:
                        return {
                            "url": current_url,
                            "status": "redirect_missing_location",
                            "http_status": status_code,
                            "source_domain": None,
                        }

                    current_url = urljoin(current_url, location)

                    if not validate_url(current_url):
                        return {
                            "url": current_url,
                            "status": "unsafe_redirect",
                            "http_status": status_code,
                            "source_domain": None,
                        }

                    continue

                response.close()

                source_domain = (
                    urlparse(current_url).hostname or ""
                ).lower()

                if not 200 <= status_code < 300:
                    status = "http_error"

                elif (
                    source_domain == "news.google.com"
                    or source_domain.endswith(".news.google.com")
                ):
                    status = "unresolved"

                else:
                    status = "resolved"

                return {
                    "url": current_url,
                    "status": status,
                    "http_status": status_code,
                    "source_domain": source_domain,
                }

            return {
                "url": current_url,
                "status": "too_many_redirects",
                "http_status": None,
                "source_domain": None,
            }

    except requests.RequestException as error:
        print(f"URL resolution failed: {error}")

        return {
            "url": url,
            "status": "request_failed",
            "http_status": None,
            "source_domain": None,
        }


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        jobs = json.load(file)

    resolved_jobs = []

    for index, job in enumerate(jobs, start=1):
        original_url = job.get("link", "")

        print(f"\nResolving job {index}/{len(jobs)}")
        print(job.get("title", "Unknown title")[:100])

        result = resolve_url(original_url)

        updated_job = job.copy()

        updated_job["original_source_url"] = original_url
        updated_job["resolved_source_url"] = result["url"]
        updated_job["resolution_status"] = result["status"]
        updated_job["http_status"] = result["http_status"]
        updated_job["source_domain"] = result["source_domain"]

        # Publisher metadata is not proof of an original job-post URL.
        updated_job["publisher_name"] = job.get("source_name")
        updated_job["publisher_url"] = job.get("source_url")

        print("Status:", result["status"])
        print("Domain:", result["source_domain"])
        print("Resolved:", result["url"][:200])

        resolved_jobs.append(updated_job)

    Path(OUTPUT_FILE).parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            resolved_jobs,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\nProcessed jobs:", len(resolved_jobs))
    print("Saved to:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
