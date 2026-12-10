
import time
import requests
import xml.etree.ElementTree as ET

from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime


DAYS_LIMIT = 15
MAX_RETRIES = 3

SEARCH_QUERIES = [
    'site:linkedin.com/posts "hiring" "DevOps" "Terraform"',
    'site:linkedin.com/posts "GCP" "Kubernetes" "DevOps Engineer"',
    'site:linkedin.com/posts "Platform Engineer" hiring',
    'site:linkedin.com/posts "SRE" "Terraform" hiring',
]

RSS_URL = "https://news.google.com/rss/search?q={}&hl=en-IN&gl=IN&ceid=IN:en"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; JobOutreachAgent/1.0)"
}


def is_recent(pub_date):
    try:
        published_date = parsedate_to_datetime(pub_date)

        if published_date.tzinfo is None:
            published_date = published_date.replace(tzinfo=timezone.utc)

        cutoff_date = datetime.now(timezone.utc) - timedelta(days=DAYS_LIMIT)

        return published_date >= cutoff_date

    except Exception:
        return False


def search_jobs(query):
    url = RSS_URL.format(requests.utils.quote(query))

    response = None

    for attempt in range(MAX_RETRIES):
        try:
            response = requests.get(
                url,
                headers=HEADERS,
                timeout=15,
            )

            if response.status_code in (429, 500, 502, 503, 504):
                status_code = response.status_code

                if attempt == MAX_RETRIES - 1:
                    response.raise_for_status()

                retry_after = response.headers.get("Retry-After")

                try:
                    wait_time = min(max(int(retry_after), 1), 30)
                except (TypeError, ValueError):
                    wait_time = 2 ** attempt

                print(
                    f"Google News returned HTTP {status_code}. "
                    f"Retrying in {wait_time} seconds..."
                )

                response.close()
                response = None
                time.sleep(wait_time)
                continue

            response.raise_for_status()
            break

        except requests.RequestException:
            if response is not None:
                response.close()
            raise

    if response is None:
        return []

    try:
        root = ET.fromstring(response.content)
    finally:
        response.close()

    results = []

    for item in root.findall(".//item"):
        pub_date = item.findtext("pubDate", default="")

        # Only include posts published within the last 15 days.
        if not is_recent(pub_date):
            continue

        title = item.findtext("title", default="")
        link = item.findtext("link", default="")
        description = item.findtext("description", default="")

        # Extract publisher metadata from Google News RSS.
        source_element = item.find("source")

        source_name = (
            source_element.text.strip()
            if source_element is not None and source_element.text
            else None
        )

        source_url = (
            source_element.get("url")
            if source_element is not None
            else None
        )

        results.append({
            "title": title,
            "link": link,
            "pubDate": pub_date,
            "description": description,
            "query": query,
            "source_name": source_name,
            "source_url": source_url,
        })

    results.sort(
        key=lambda job: parsedate_to_datetime(job["pubDate"]).timestamp(),
        reverse=True,
    )

    return results


def discover_jobs():
    all_jobs = []

    for query in SEARCH_QUERIES:
        print(f"\nSearching: {query}")

        try:
            jobs = search_jobs(query)
            all_jobs.extend(jobs)

            print(f"Found {len(jobs)} recent posts")

        except requests.HTTPError as error:
            print(f"Search failed due to HTTP error: {error}")

        except requests.RequestException as error:
            print(f"Search failed due to connection error: {error}")

        except ET.ParseError as error:
            print(f"Search failed due to invalid RSS response: {error}")

    # Deduplicate using RSS link, retaining the newest published entry.
    unique_jobs = {}

    for job in all_jobs:
        link = job.get("link")

        if not link:
            continue

        published = parsedate_to_datetime(job["pubDate"])

        existing = unique_jobs.get(link)

        if existing is None:
            unique_jobs[link] = job
            continue

        existing_published = parsedate_to_datetime(existing["pubDate"])

        if published > existing_published:
            unique_jobs[link] = job

    # Return all unique jobs newest first.
    return sorted(
        unique_jobs.values(),
        key=lambda job: parsedate_to_datetime(job["pubDate"]).timestamp(),
        reverse=True,
    )


if __name__ == "__main__":
    jobs = discover_jobs()

    print(f"\n{'=' * 60}")
    print(f"DISCOVERED JOB POSTS (LAST {DAYS_LIMIT} DAYS)")
    print(f"{'=' * 60}")
    print(f"Total unique jobs: {len(jobs)}")

    for i, job in enumerate(jobs, 1):
        print(f"\n{i}. {job['title']}")
        print(f"   Published: {job['pubDate']}")
        print(f"   Publisher: {job.get('source_name')}")
        print(f"   Publisher URL: {job.get('source_url')}")
        print(f"   RSS Link: {job['link']}")
