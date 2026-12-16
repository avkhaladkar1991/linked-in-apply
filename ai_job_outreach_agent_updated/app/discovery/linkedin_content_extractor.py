import json
import re
import time
from pathlib import Path
from html.parser import HTMLParser
import requests

PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"
INPUT_FILE = DATA_DIR / "discovered_jobs.json"
OUTPUT_FILE = DATA_DIR / "linkedin_enriched_jobs.json"
REQUEST_TIMEOUT = 20
REQUEST_DELAY = 2
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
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
    patterns = [r"\bdm me\b", r"\bdirect message me\b", r"\bmessage me on linkedin\b", r"\binbox me\b", r"\breach out via linkedin\b", r"\bsend me a linkedin message\b"]
    return any(re.search(pattern, text) for pattern in patterns)


def extract_page_content(url):
    result = {"page_title": None, "page_description": None, "emails": [], "linkedin_dm_invitation": False, "extraction_status": "failed", "http_status": None, "error": None}
    try:
        response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        result["http_status"] = response.status_code
        if response.status_code != 200:
            result.update(extraction_status="http_error", error=f"HTTP {response.status_code}")
            return result
        parser = LinkedInPageParser()
        parser.feed(response.text)
        metadata = parser.metadata
        title = metadata.get("og:title") or metadata.get("twitter:title") or " ".join(parser.title)
        description = metadata.get("og:description") or metadata.get("description") or metadata.get("twitter:description")
        page_text = " ".join(v for v in (title, description) if v)
        login_indicators = ["sign in to linkedin", "join linkedin", "linkedin login"]
        if any(indicator in response.text.lower() for indicator in login_indicators) and not description:
            result.update(extraction_status="login_required", error="LinkedIn login required")
            return result
        result.update(page_title=title, page_description=description, emails=extract_emails(page_text), linkedin_dm_invitation=detect_linkedin_dm(page_text))
        result["extraction_status"] = "success" if title or description else "no_public_content"
        return result
    except requests.RequestException as exc:
        result.update(error=str(exc), extraction_status="request_failed")
        return result
    except Exception as exc:
        result.update(error=str(exc), extraction_status="parsing_failed")
        return result


def main():
    if not INPUT_FILE.exists():
        print(f"Input file not found: {INPUT_FILE}")
        return []
    with INPUT_FILE.open(encoding="utf-8") as f:
        jobs = json.load(f)
    print(f"Loaded {len(jobs)} discovered jobs.\nStarting public LinkedIn page extraction...\n")
    enriched_jobs = []
    for index, job in enumerate(jobs, 1):
        url = job.get("original_url")
        print(f"[{index}/{len(jobs)}] {url}")
        if not url or "linkedin.com/" not in url.lower():
            extraction = {"page_title": None, "page_description": None, "extraction_status": "invalid_url", "error": "Missing or invalid LinkedIn URL", "emails": [], "linkedin_dm_invitation": False, "http_status": None}
        else:
            extraction = extract_page_content(url)
        enriched_jobs.append({**job, **extraction})
        print(f"  Status: {extraction['extraction_status']} | Emails: {extraction.get('emails', [])}")
        time.sleep(REQUEST_DELAY)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(enriched_jobs, f, indent=4, ensure_ascii=False)
    successful = sum(j.get("extraction_status") == "success" for j in enriched_jobs)
    print("\n" + "=" * 55 + "\nLINKEDIN CONTENT EXTRACTION SUMMARY\n" + "=" * 55)
    print(f"Total jobs: {len(enriched_jobs)}\nSuccessful: {successful}\nNot successful: {len(enriched_jobs) - successful}\nSaved to: {OUTPUT_FILE}")
    return enriched_jobs


if __name__ == "__main__":
    main()
