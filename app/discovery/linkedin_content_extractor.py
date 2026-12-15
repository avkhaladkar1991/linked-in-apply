
import json
import re
import time
from pathlib import Path
from html.parser import HTMLParser

import requests


PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"

INPUT_FILE = DATA_DIR / "discovered_jobs.json"
OUTPUT_FILE = DATA_DIR / "extracted_job_details.json"

REQUEST_TIMEOUT = 20
REQUEST_DELAY = 2

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


class LinkedInPageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.metadata = {}
        self.title = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "meta":
            key = attrs.get("property") or attrs.get("name")
            content = attrs.get("content")

            if key and content:
                self.metadata[key.lower()] = content.strip()

        elif tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title and data.strip():
            self.title.append(data.strip())


def extract_emails(text):
    pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
    return sorted(set(re.findall(pattern, text or "")))


def detect_linkedin_dm(text):
    text = (text or "").lower()

    patterns = [
        r"\bdm me\b",
        r"\bdirect message me\b",
        r"\bmessage me on linkedin\b",
        r"\binbox me\b",
        r"\breach out via linkedin\b",
        r"\bsend me a linkedin message\b",
    ]

    return any(re.search(pattern, text) for pattern in patterns)


def extract_page_content(url):
    result = {
        "page_title": None,
        "page_description": None,
        "emails": [],
        "linkedin_dm_invitation": False,
        "extraction_status": "failed",
        "http_status": None,
        "error": None,
    }

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True,
        )

        result["http_status"] = response.status_code

        if response.status_code != 200:
            result["extraction_status"] = "http_error"
            result["error"] = f"HTTP {response.status_code}"
            return result

        parser = LinkedInPageParser()
        parser.feed(response.text)

        metadata = parser.metadata

        title = (
            metadata.get("og:title")
            or metadata.get("twitter:title")
            or " ".join(parser.title)
        )

        description = (
            metadata.get("og:description")
            or metadata.get("description")
            or metadata.get("twitter:description")
        )

        page_text = " ".join(
            value for value in [title, description] if value
        )

        login_indicators = [
            "sign in to linkedin",
            "join linkedin",
            "linkedin login",
        ]

        if any(indicator in response.text.lower()
               for indicator in login_indicators):
            if not description:
                result["extraction_status"] = "login_required"
                result["error"] = "LinkedIn login required"
                return result

        result["page_title"] = title
        result["page_description"] = description
        result["emails"] = extract_emails(page_text)
        result["linkedin_dm_invitation"] = detect_linkedin_dm(page_text)

        if title or description:
            result["extraction_status"] = "success"
        else:
            result["extraction_status"] = "no_public_content"

        return result

    except requests.RequestException as exc:
        result["error"] = str(exc)
        result["extraction_status"] = "request_failed"
        return result

    except Exception as exc:
        result["error"] = str(exc)
        result["extraction_status"] = "parsing_failed"
        return result


def main():
    if not INPUT_FILE.exists():
        print(f"Input file not found: {INPUT_FILE}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        jobs = json.load(file)

    print(f"Loaded {len(jobs)} discovered jobs.")
    print("Starting public LinkedIn page extraction...\n")

    extracted_jobs = []

    for index, job in enumerate(jobs, start=1):
        url = job.get("original_url")

        print(f"[{index}/{len(jobs)}] {url}")

        if not url or "linkedin.com/" not in url.lower():
            extraction = {
                "extraction_status": "invalid_url",
                "error": "Missing or invalid LinkedIn URL",
                "emails": [],
                "linkedin_dm_invitation": False,
            }
        else:
            extraction = extract_page_content(url)

        enriched_job = {
            **job,
            **extraction,
        }

        extracted_jobs.append(enriched_job)

        print(f"  Status: {extraction['extraction_status']}")
        print(f"  Emails: {extraction.get('emails', [])}")

        time.sleep(REQUEST_DELAY)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            extracted_jobs,
            file,
            indent=4,
            ensure_ascii=False,
        )

    successful = sum(
        1 for job in extracted_jobs
        if job.get("extraction_status") == "success"
    )

    print("\n" + "=" * 55)
    print("LINKEDIN CONTENT EXTRACTION SUMMARY")
    print("=" * 55)
    print(f"Total jobs: {len(extracted_jobs)}")
    print(f"Successful: {successful}")
    print(f"Not successful: {len(extracted_jobs) - successful}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
