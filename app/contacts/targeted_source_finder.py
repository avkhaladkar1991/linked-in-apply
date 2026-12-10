
import json
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse, unquote

import serpapi
from dotenv import load_dotenv


load_dotenv()

INPUT_FILE = "data/extracted_job_details.json"
OUTPUT_FILE = "data/targeted_job_sources.json"

CACHE_FILE = "data/targeted_search_cache.json"
USAGE_FILE = "data/search_usage.json"

MONTHLY_LIMIT = 250
MAX_SEARCHES_PER_RUN = 20
MAX_CANDIDATES = 5
MIN_RELEVANCE_SCORE = 0.20

SEARCH_ENGINE = "google"
COUNTRY = "in"
LANGUAGE = "en"

client = serpapi.Client(api_key=os.getenv("SERPAPI_KEY"))


# ---------------------------------------------------------
# JSON HELPERS
# ---------------------------------------------------------

def load_json(path, default):
    if not os.path.exists(path):
        return default

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return default


def save_json(path, data):
    directory = os.path.dirname(path)

    if directory:
        os.makedirs(directory, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def clean_text(value):
    if not value:
        return ""

    return str(value).strip()


# ---------------------------------------------------------
# SKILL CLEANING
# ---------------------------------------------------------

def clean_skills(skills):
    cleaned = []
    seen = set()

    if not isinstance(skills, list):
        return cleaned

    for skill in skills:
        skill = clean_text(skill)

        if not skill:
            continue

        normalized = skill.lower()

        if re.search(
            r"\b\d+\s*[-+]\s*\d*\s*years?\b",
            normalized
        ):
            continue

        if re.search(
            r"\b\d+\s+years?\s+(of\s+)?experience\b",
            normalized
        ):
            continue

        if normalized not in seen:
            cleaned.append(skill)
            seen.add(normalized)

    return cleaned


# ---------------------------------------------------------
# SEARCH QUERY GENERATION
# ---------------------------------------------------------

def build_query(details):
    if not isinstance(details, dict):
        details = {}

    company = clean_text(details.get("company"))
    role = clean_text(details.get("job_title"))
    location = clean_text(details.get("location"))

    skills = clean_skills(details.get("required_skills", []))

    parts = []

    if company:
        parts.append(company)

    if role:
        parts.append(role)

    if location:
        parts.append(location)

    if not company and skills:
        parts.extend(skills[:3])

    query = " ".join(parts).strip()

    if not query:
        query = "DevOps Engineer Kubernetes Terraform"

    query += " job careers hiring"

    return query


# ---------------------------------------------------------
# USAGE TRACKING
# ---------------------------------------------------------

def get_month():
    return datetime.now().strftime("%Y-%m")


def load_usage():
    usage = load_json(USAGE_FILE, {})

    if not isinstance(usage, dict):
        return 0

    tracker = usage.get("targeted_source_finder", {})

    if not isinstance(tracker, dict):
        return 0

    if tracker.get("month") == get_month():
        try:
            return max(0, int(tracker.get("count", 0)))
        except (TypeError, ValueError):
            return 0

    return 0


def update_usage(count):
    usage = load_json(USAGE_FILE, {})

    if not isinstance(usage, dict):
        usage = {}

    usage["targeted_source_finder"] = {
        "month": get_month(),
        "count": count
    }

    save_json(USAGE_FILE, usage)


# ---------------------------------------------------------
# URL QUALITY FILTERING
# ---------------------------------------------------------

GENERIC_PATH_PATTERNS = [
    r"/jobs/search",
    r"/jobs/collections",
    r"/jobs/category",
    r"/job-search",
    r"/job-search-results",
    r"/search/jobs",
    r"/search-results",
    r"/jobs/?$",
    r"/careers/?$",
    r"/career-opportunities/?$",
    r"/job-openings/?$",
    r"/job-listings/?$",
    r"/jobs-in-[^/]+/?$",
    r"/[^/]+-jobs-in-[^/]+/?$",
]

SOCIAL_MEDIA_DOMAINS = {
    "instagram.com",
    "facebook.com",
    "tiktok.com",
    "x.com",
    "twitter.com",
}

GENERIC_RESULT_TITLE_PATTERNS = [
    r"\b\d+\s+.*\bjobs?\s+in\b",
    r"\bjobs?\s+in\b",
    r"\bjobs?\s+near\b",
    r"\bapply to\s+\d+\b",
    r"\b\d+\+?\s+(?:verified\s+)?vacancies\b",
    r"\bnow hiring\b",
    r"\bjob openings?\b",
    r"\bjob listings?\b",
    r"\bcareer opportunities\b",
]

GENERIC_QUERY_DOMAINS = {
    "indeed.com",
    "glassdoor.com",
    "naukri.com",
    "linkedin.com",
}


def _host_matches_domain(host, domain):
    return host == domain or host.endswith("." + domain)


def is_generic_search_page(url):
    """
    Reject search/category pages and social-media posts.

    Individual job-detail pages remain eligible for manual review.
    """
    if not isinstance(url, str) or not url.strip():
        return True

    try:
        parsed = urlparse(url.strip())

        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return True

        host = parsed.hostname.lower().removeprefix("www.")
        path = unquote(parsed.path).lower().rstrip("/")

        if (
            host == "news.google.com"
            or host == "google.com"
            or host.endswith(".google.com")
            or host == "google.co.in"
            or host.endswith(".google.co.in")
        ):
            return True

        if any(_host_matches_domain(host, domain) for domain in SOCIAL_MEDIA_DOMAINS):
            return True

        for pattern in GENERIC_PATH_PATTERNS:
            if re.search(pattern, path):
                return True

        if host.endswith("indeed.com") and re.match(
            r"^/q-.+-jobs(?:\.html)?$", path
        ):
            return True

        if (
            host.endswith("glassdoor.com")
            or host.endswith("glassdoor.co.in")
            or host.endswith("glassdoor.ie")
        ) and re.match(r"^/job/[^/]+-jobs(?:-|$)", path):
            return True

        if host.endswith("linkedin.com") and (
            re.match(r"^/jobs/[^/]+-jobs(?:/|$)", path)
            or path == "/jobs"
        ):
            return True

        if host.endswith("naukri.com") and re.match(
            r"^/[^/]+-jobs(?:-in-[^/]+)?$", path
        ):
            return True

        query = parsed.query.lower()
        if any(
            _host_matches_domain(host, domain)
            for domain in GENERIC_QUERY_DOMAINS
        ):
            if any(
                marker in query
                for marker in (
                    "q=", "query=", "keywords=", "search=", "location="
                )
            ):
                return True

        if host == "jobs.joindevops.com" and path == "/jobs/remote":
            return True

        return False

    except (ValueError, TypeError):
        return True


def is_generic_result_title(title):
    """Reject result titles that describe a job search, not one vacancy."""
    normalized = clean_text(title).lower()
    if not normalized:
        return True

    return any(
        re.search(pattern, normalized)
        for pattern in GENERIC_RESULT_TITLE_PATTERNS
    )


def company_match_tokens(company):
    """Return distinctive company-name tokens for conservative matching."""
    ignored = {
        "private", "limited", "ltd", "pvt", "inc", "llc", "corp",
        "corporation", "company", "co", "technologies", "technology",
        "solutions", "services", "india",
    }
    tokens = re.findall(r"[a-z0-9]+", clean_text(company).lower())
    return {
        token for token in tokens
        if len(token) > 2 and token not in ignored
    }


def has_company_match(result, company):
    """
    Check whether a named employer is represented in the result.

    This is a relevance signal, not proof that the employer published
    or currently owns the vacancy.
    """
    tokens = company_match_tokens(company)
    if not tokens:
        return True

    parsed = urlparse(clean_text(result.get("link")))
    host = (parsed.hostname or "").lower()
    searchable = " ".join(
        [
            clean_text(result.get("title")),
            clean_text(result.get("snippet")),
            host.replace(".", " "),
        ]
    ).lower()

    matched_tokens = [
        token for token in tokens if contains_term(searchable, token)
    ]
    required_matches = min(2, len(tokens))
    return len(matched_tokens) >= required_matches


def classify_source(result, company):
    """
    Label source type for prioritization. This does not verify the posting.
    """
    parsed = urlparse(clean_text(result.get("link")))
    host = (parsed.hostname or "").lower().removeprefix("www.")
    company_tokens = company_match_tokens(company)

    host_company_match = any(
        contains_term(host.replace(".", " "), token)
        for token in company_tokens
    )

    if company_tokens and host_company_match:
        return "possible_company_host"
    return "third_party_individual_listing"


# ---------------------------------------------------------
# RELEVANCE SCORING
# ---------------------------------------------------------

def contains_term(text, term):
    if not text or not term:
        return False

    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(term.lower())
        + r"(?![a-z0-9])"
    )

    return bool(re.search(pattern, text.lower()))


def is_relevant_job_title(result_title, job_title):
    """Check role relevance using the candidate's title only.

    Snippets and URLs are deliberately excluded here so that matching
    skills mentioned in a description cannot make an unrelated vacancy
    pass the job-identity check.
    """
    result_title = clean_text(result_title).lower()
    job_title = clean_text(job_title).lower()

    # Parenthetical text often contains skills or specializations rather
    # than the core role (for example: "Cloud Engineer (AWS & Terraform)").
    job_title = re.sub(r"\([^)]*\)", "", job_title)

    stop_words = {
        "senior", "sr", "junior", "jr", "lead", "principal", "staff",
        "associate", "mid", "engineer", "engineering", "role", "job",
        "hiring", "the", "and", "of", "at",
    }

    role_words = set(re.findall(r"[a-z0-9+#.]+", job_title))
    role_words -= stop_words

    # If the extracted title contains no distinguishing role terms, do not
    # reject a result based on an unreliable title comparison.
    if not role_words:
        return True

    matches = [
        word for word in role_words
        if contains_term(result_title, word)
    ]

    required_matches = max(1, (len(role_words) + 1) // 2)
    return len(matches) >= required_matches


def relevance_score(result, details):
    title = clean_text(result.get("title", "")).lower()
    snippet = clean_text(result.get("snippet", "")).lower()
    url = clean_text(result.get("link", "")).lower()

    combined = f"{title} {snippet} {url}"

    company = clean_text(details.get("company"))
    role = clean_text(details.get("job_title"))
    location = clean_text(details.get("location"))

    score = 0.0
    matched = []

    # Company match: 40%
    if company and contains_term(combined, company):
        score += 0.40
        matched.append(company.lower())

    # Job title match: 35%
    role_words = set(
        re.findall(r"[a-z0-9+#.]+", role.lower())
    )

    role_words -= {
        "engineer",
        "role",
        "job",
        "hiring",
        "the",
        "and",
        "of",
        "at"
    }

    role_matches = [
        word for word in role_words
        if contains_term(combined, word)
    ]

    if role_words:
        role_ratio = len(role_matches) / len(role_words)
        score += role_ratio * 0.35
        matched.extend(role_matches)

    # Location match: 15%
    if location and contains_term(combined, location):
        score += 0.15
        matched.append(location.lower())

    # Required skills match: 10%
    skills = clean_skills(details.get("required_skills", []))

    skill_matches = [
        skill for skill in skills
        if contains_term(combined, skill)
    ]

    if skills:
        score += min(
            len(skill_matches) / len(skills),
            1
        ) * 0.10

        matched.extend(skill_matches)

    return round(min(score, 1.0), 3), list(dict.fromkeys(matched))


# ---------------------------------------------------------
# GOOGLE SEARCH
# ---------------------------------------------------------

def search_google(query, cache):
    if query in cache:
        print("Using cached results.")
        return cache[query], False

    print("Searching Google via SerpApi...")

    response = client.search({
        "engine": SEARCH_ENGINE,
        "q": query,
        "gl": COUNTRY,
        "hl": LANGUAGE
    })

    results = response.get("organic_results", [])

    cache[query] = results

    return results, True


# ---------------------------------------------------------
# JOB PROCESSING
# ---------------------------------------------------------

def process_job(job, cache):
    original_job = job.get("original_job", {})
    details = job.get("extracted_details") or {}

    if not isinstance(original_job, dict):
        original_job = {}

    if not isinstance(details, dict):
        details = {}

    query = build_query(details)

    print(f"Query: {query}")

    search_results, searched = search_google(query, cache)

    candidates = []
    rejected_count = 0
    rejected_title_count = 0
    rejected_generic_title_count = 0
    rejected_company_mismatch_count = 0
    seen_urls = set()

    for result in search_results:
        if not isinstance(result, dict):
            continue

        url = clean_text(result.get("link"))

        if is_generic_search_page(url):
            rejected_count += 1
            continue

        if is_generic_result_title(result.get("title", "")):
            rejected_generic_title_count += 1
            continue

        normalized_url = url.rstrip("/").lower()

        if normalized_url in seen_urls:
            continue

        seen_urls.add(normalized_url)

        # Validate the vacancy title before considering company, location,
        # snippet, URL, or skills for relevance ranking.
        if not is_relevant_job_title(
            result.get("title", ""),
            details.get("job_title", "")
        ):
            rejected_title_count += 1
            continue

        company = clean_text(details.get("company"))
        if company and not has_company_match(result, company):
            rejected_company_mismatch_count += 1
            continue

        score, matched = relevance_score(result, details)

        if score < MIN_RELEVANCE_SCORE:
            continue

        candidates.append({
            "title": result.get("title"),
            "url": url,
            "snippet": result.get("snippet"),
            "relevance_score": score,
            "matched_keywords": matched,
            "source_type": classify_source(result, company),
            "verification_status": "not_verified"
        })

    candidates.sort(
        key=lambda x: (
            x.get("source_type") == "possible_company_host",
            x.get("relevance_score", 0)
        ),
        reverse=True
    )

    return {
        "original_job": original_job,
        "extracted_details": details,
        "search_query": query,
        "search_performed": searched,
        "candidate_sources": candidates[:MAX_CANDIDATES],
        "rejected_generic_pages": rejected_count,
        "rejected_irrelevant_titles": rejected_title_count,
        "rejected_generic_result_titles": rejected_generic_title_count,
        "rejected_company_mismatches": rejected_company_mismatch_count,
        "source_status": "candidate_search_not_verified"
    }


# ---------------------------------------------------------
# MAIN PIPELINE
# ---------------------------------------------------------

def main():
    if not os.getenv("SERPAPI_KEY"):
        print("ERROR: SERPAPI_KEY environment variable is not configured.")
        return

    if not os.path.exists(INPUT_FILE):
        print(f"Input file not found: {INPUT_FILE}")
        return

    jobs = load_json(INPUT_FILE, [])

    if not isinstance(jobs, list):
        print("ERROR: Extracted jobs file must contain a JSON list.")
        return

    cache = load_json(CACHE_FILE, {})

    if not isinstance(cache, dict):
        cache = {}

    usage_count = load_usage()

    searches_this_run = 0
    processed_jobs = []

    print(f"Loaded {len(jobs)} extracted jobs.")
    print(
        f"Current monthly tracked usage: "
        f"{usage_count}/{MONTHLY_LIMIT}"
    )
    print("=" * 70)

    for index, job in enumerate(jobs, start=1):
        print(f"\n[{index}/{len(jobs)}]")

        if not isinstance(job, dict):
            processed_jobs.append({
                "source_status": "invalid_job_record",
                "candidate_sources": []
            })
            continue

        original_job = job.get("original_job", {})
        details = job.get("extracted_details") or {}

        if not isinstance(original_job, dict):
            original_job = {}

        if not isinstance(details, dict):
            details = {}

        query = build_query(details)

        is_cached = query in cache

        # Cached queries do not consume a new search.
        if not is_cached:
            if searches_this_run >= MAX_SEARCHES_PER_RUN:
                print("Per-run search limit reached.")

                processed_jobs.append({
                    "original_job": original_job,
                    "extracted_details": details,
                    "search_query": query,
                    "search_performed": False,
                    "candidate_sources": [],
                    "source_status": "search_limit_reached"
                })
                continue

            if usage_count + searches_this_run >= MONTHLY_LIMIT:
                print("Monthly search limit reached.")

                processed_jobs.append({
                    "original_job": original_job,
                    "extracted_details": details,
                    "search_query": query,
                    "search_performed": False,
                    "candidate_sources": [],
                    "source_status": "search_limit_reached"
                })
                continue

        try:
            result = process_job(job, cache)

            if result["search_performed"]:
                searches_this_run += 1

            processed_jobs.append(result)

            for candidate in result["candidate_sources"][:3]:
                print(
                    f"Score: {candidate['relevance_score']} | "
                    f"{candidate.get('title')}"
                )

            print(
                f"Rejected generic pages: "
                f"{result['rejected_generic_pages']}"
            )
            print(
                f"Rejected unrelated job titles: "
                f"{result.get('rejected_irrelevant_titles', 0)}"
            )
            print(
                f"Rejected generic result titles: "
                f"{result.get('rejected_generic_result_titles', 0)}"
            )
            print(
                f"Rejected company mismatches: "
                f"{result.get('rejected_company_mismatches', 0)}"
            )

        except Exception:
            print("Search failed. Check API configuration and connectivity.")

            processed_jobs.append({
                "original_job": original_job,
                "extracted_details": details,
                "search_query": query,
                "search_performed": False,
                "candidate_sources": [],
                "source_status": "search_failed"
            })

    save_json(CACHE_FILE, cache)
    save_json(OUTPUT_FILE, processed_jobs)

    update_usage(usage_count + searches_this_run)

    print("\n" + "=" * 70)
    print("TARGETED SOURCE SEARCH COMPLETED")
    print("=" * 70)
    print(f"Jobs processed: {len(processed_jobs)}")
    print(f"New Google searches: {searches_this_run}")
    print(
        f"Tracked monthly usage: "
        f"{usage_count + searches_this_run}/{MONTHLY_LIMIT}"
    )
    print(f"Output: {OUTPUT_FILE}")
    print(f"Cache: {CACHE_FILE}")


if __name__ == "__main__":
    main()
