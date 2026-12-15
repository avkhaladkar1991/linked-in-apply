
import json
import time
import requests
import xml.etree.ElementTree as ET

from pathlib import Path
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser

from googlenewsdecoder import gnewsdecoder


# ==================================================
# CONFIGURATION
# ==================================================

DAYS_LIMIT = 15
FETCH_TIMEOUT = 20

PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_FILE = DATA_DIR / "discovered_jobs.json"

SEARCH_QUERIES = [
    'site:linkedin.com/posts "hiring" "DevOps" "Terraform"',
    'site:linkedin.com/posts "GCP" "Kubernetes" "DevOps Engineer"',
    'site:linkedin.com/posts "Platform Engineer" hiring',
    'site:linkedin.com/posts "SRE" "Terraform" hiring',
]

RSS_URL = "https://news.google.com/rss/search"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# ==================================================
# HTML PARSER
# ==================================================

class PageTextParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.skip_tags = {"script", "style", "noscript", "svg"}
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self.skip_tags and self.skip_depth > 0:
            self.skip_depth -= 1

    def handle_data(self, data):
        if self.skip_depth == 0:
            text = data.strip()
            if text:
                self.text_parts.append(text)

    def get_text(self):
        return " ".join(self.text_parts)


# ==================================================
# DATE FILTER
# ==================================================

def is_recent(pub_date):

    if not pub_date:
        return False

    try:
        published = parsedate_to_datetime(pub_date)

        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)

        cutoff = datetime.now(timezone.utc) - timedelta(days=DAYS_LIMIT)

        return published >= cutoff

    except (TypeError, ValueError, OverflowError):
        return False


# ==================================================
# HTML CLEANING
# ==================================================

def clean_html(html):

    if not html:
        return ""

    parser = PageTextParser()

    try:
        parser.feed(html)
        return unescape(parser.get_text()).strip()

    except Exception:
        return unescape(html).strip()


# ==================================================
# GOOGLE NEWS URL RESOLUTION
# ==================================================


def resolve_google_news_url(rss_url):
    """
    Resolve Google News RSS URLs with automatic retries.
    Compatible with googlenewsdecoder 0.2.2.
    """

    if not rss_url:
        return None, "missing_url"

    if "news.google.com" not in rss_url.lower():
        return rss_url, "already_original_url"

    max_attempts = 3

    for attempt in range(1, max_attempts + 1):
        try:
            print(f"  Resolution attempt {attempt}/{max_attempts}")

            result = gnewsdecoder(
                rss_url,
                interval=1,
                timeout=30
            )

            if result and result.get("success") is True:
                original_url = result.get("decoded_url")

                if original_url:
                    return original_url, "resolved"

            message = (
                result.get("message", "URL resolution failed")
                if result else "Empty decoder response"
            )

            print(f"  Attempt failed: {message}")

        except Exception as exc:
            print(f"  Attempt failed: {exc}")

        if attempt < max_attempts:
            time.sleep(3 * attempt)

    return None, "resolution_failed_after_3_attempts"

# ==================================================
# GOOGLE NEWS RSS SEARCH
# ==================================================

def search_jobs(query):
    """Search Google News RSS and return recent job posts."""

    params = {
        "q": query,
        "hl": "en-IN",
        "gl": "IN",
        "ceid": "IN:en"
    }

    try:
        response = requests.get(
            RSS_URL,
            params=params,
            headers=HEADERS,
            timeout=FETCH_TIMEOUT
        )

        response.raise_for_status()

        root = ET.fromstring(response.content)
        items = root.findall(".//item")

        jobs = []

        for item in items:

            title = item.findtext("title", default="").strip()
            link = item.findtext("link", default="").strip()
            pub_date = item.findtext("pubDate", default="").strip()

            description = item.findtext(
                "description",
                default=""
            )

            source_element = item.find("source")

            source = (
                source_element.text.strip()
                if source_element is not None and source_element.text
                else ""
            )

            if not title or not link:
                continue

            if not is_recent(pub_date):
                continue

            jobs.append({
                "title": unescape(title),
                "link": link,
                "pubDate": pub_date,
                "description": clean_html(description),
                "query": query,
                "source": source,
                "original_url": None,
                "url_resolution_status": "not_attempted"
            })

        return jobs

    except requests.RequestException as exc:
        print(f"Google News request failed: {exc}")
        return []

    except ET.ParseError as exc:
        print(f"RSS parsing failed: {exc}")
        return []

    except Exception as exc:
        print(f"Unexpected search error: {exc}")
        return []


# ==================================================
# JOB URL ENRICHMENT
# ==================================================

def enrich_job(job):
    """Resolve and store the original job post URL."""

    rss_url = job.get("link", "")

    original_url, resolution_status = resolve_google_news_url(rss_url)

    job["original_url"] = original_url
    job["url_resolution_status"] = resolution_status

    print(f"URL resolution: {resolution_status}")

    return job


# ==================================================
# SAVE DISCOVERED JOBS
# ==================================================

def save_jobs(jobs):

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            jobs,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(f"\nJobs saved to: {OUTPUT_FILE}")


# ==================================================
# DISCOVER JOBS
# ==================================================

def discover_jobs():
    """Search all queries, deduplicate and resolve original URLs."""

    all_jobs = []
    seen_urls = set()

    for query in SEARCH_QUERIES:

        print(f"\nSearching: {query}")

        jobs = search_jobs(query)

        print(f"Recent jobs found: {len(jobs)}")

        for job in jobs:

            rss_url = job.get("link", "")

            if rss_url in seen_urls:
                continue

            seen_urls.add(rss_url)
            all_jobs.append(job)

        time.sleep(1)

    # Sort newest first
    def sort_date(job):
        try:
            return parsedate_to_datetime(job["pubDate"])
        except (TypeError, ValueError):
            return datetime.min.replace(tzinfo=timezone.utc)

    all_jobs.sort(key=sort_date, reverse=True)

    print(f"\nTotal unique recent jobs: {len(all_jobs)}")

    resolved_jobs = []

    for index, job in enumerate(all_jobs, start=1):

        print(
            f"\n[{index}/{len(all_jobs)}] "
            f"{job['title'][:100]}"
        )

        resolved_jobs.append(enrich_job(job))

        time.sleep(1)

    return resolved_jobs


# ==================================================
# MAIN
# ==================================================

if __name__ == "__main__":

    print("\nStarting job discovery...\n")

    jobs = discover_jobs()

    save_jobs(jobs)

    resolved_count = sum(
        1 for job in jobs
        if job.get("url_resolution_status") == "resolved"
    )

    already_original_count = sum(
        1 for job in jobs
        if job.get("url_resolution_status") == "already_original_url"
    )

    unresolved_count = len(jobs) - resolved_count - already_original_count

    print("\n" + "=" * 60)
    print("URL RESOLUTION SUMMARY")
    print("=" * 60)

    print(f"Total jobs discovered: {len(jobs)}")
    print(f"Successfully resolved: {resolved_count}")
    print(f"Already original URLs: {already_original_count}")
    print(f"Unresolved: {unresolved_count}")

    print(f"\nSaved file: {OUTPUT_FILE}")

    print("\nJob discovery completed.")
