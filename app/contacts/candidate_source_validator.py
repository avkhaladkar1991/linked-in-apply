import json
import os
import re
from urllib.parse import (
    urlparse,
    urlunparse,
    parse_qsl,
    urlencode,
)

INPUT_FILE = "data/targeted_job_sources.json"
OUTPUT_FILE = "data/validated_job_sources.json"

GENERIC_DOMAINS = {
    "indeed.com",
    "glassdoor.com",
    "linkedin.com",
    "naukri.com",
    "adzuna.in",
    "hiringcafe.com",
    "linuxcareers.com",
}

TRACKING_PARAMETERS = {
    "gclid", "fbclid", "ref", "source",
}

JOB_SEARCH_PATHS = {
    "/jobs",
    "/job-search",
    "/search",
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    parent = os.path.dirname(path)

    if parent:
        os.makedirs(parent, exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


def normalize(text):
    if not text:
        return ""

    text = str(text).lower()
    text = re.sub(r"[^a-z0-9+#.]+", " ", text)

    return re.sub(r"\s+", " ", text).strip()


def tokenize(text):
    ignored = {
        "engineer", "engineering", "job", "jobs", "hiring",
        "role", "the", "and", "for", "with", "of", "at",
        "in", "to",
    }

    return set(normalize(text).split()) - ignored


def get_domain(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in {"http", "https"}:
            return ""

        return (parsed.hostname or "").lower().removeprefix("www.")

    except (ValueError, TypeError):
        return ""


def is_generic_domain(domain):
    return any(
        domain == generic or domain.endswith("." + generic)
        for generic in GENERIC_DOMAINS
    )


def canonicalize_url(url):
    if not isinstance(url, str) or not url.strip():
        return ""

    try:
        parsed = urlparse(url.strip())

        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return url.strip().lower()

        hostname = parsed.hostname.lower().removeprefix("www.")
        path = parsed.path.rstrip("/") or "/"

        query = [
            (key, value)
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.lower().startswith("utm_")
            and key.lower() not in TRACKING_PARAMETERS
        ]

        return urlunparse((
            parsed.scheme.lower(),
            hostname,
            path,
            "",
            urlencode(sorted(query)),
            "",
        ))

    except (ValueError, TypeError):
        return url.strip().lower()


def is_search_page(url):
    try:
        path = urlparse(url).path.lower().rstrip("/") or "/"

        return (
            path in JOB_SEARCH_PATHS
            or path.startswith("/job-search/")
            or path.startswith("/search/")
        )

    except (ValueError, TypeError):
        return False


def company_match_score(company, content):
    company = normalize(company)
    content = normalize(content)

    if not company:
        return 0, None

    # Prefer a complete company phrase, not an arbitrary token match.
    if re.search(
        r"(?<![a-z0-9])" + re.escape(company) + r"(?![a-z0-9])",
        content,
    ):
        return 40, "Exact company match"

    company_tokens = tokenize(company)
    content_tokens = tokenize(content)

    # Single-word or very short company names are too ambiguous
    # for partial-token matching.
    if len(company_tokens) < 2:
        return 0, None

    matched = company_tokens.intersection(content_tokens)
    ratio = len(matched) / len(company_tokens)

    if ratio >= 0.8:
        return 25, "Strong company keyword match"

    if ratio >= 0.5:
        return 15, "Partial company keyword match"

    return 0, None


def deduplicate_candidates(candidates):
    unique = []
    seen = set()

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue

        url = candidate.get("url") or ""
        key = canonicalize_url(url)

        if key and key in seen:
            continue

        if key:
            seen.add(key)

        unique.append(candidate)

    return unique


def evaluate_candidate(candidate, details):
    title = candidate.get("title") or ""
    snippet = candidate.get("snippet") or ""
    url = candidate.get("url") or ""

    domain = get_domain(url)
    content = normalize(f"{title} {snippet} {url}")

    score = 0
    evidence = []

    company_points, company_evidence = company_match_score(
        details.get("company"),
        content,
    )

    score += company_points

    if company_evidence:
        evidence.append(company_evidence)

    # Job title evidence
    role_tokens = tokenize(details.get("job_title"))
    content_tokens = tokenize(content)

    if role_tokens:
        matched_role_tokens = role_tokens.intersection(content_tokens)
        role_ratio = len(matched_role_tokens) / len(role_tokens)

        if role_ratio >= 0.8:
            score += 30
            evidence.append("Strong job title match")
        elif role_ratio >= 0.5:
            score += 20
            evidence.append("Partial job title match")
        elif role_ratio > 0:
            score += 10
            evidence.append("Weak job title match")

    # Location evidence
    location_tokens = tokenize(details.get("location"))

    if location_tokens:
        matched_location_tokens = location_tokens.intersection(
            content_tokens
        )

        if location_tokens.issubset(content_tokens):
            score += 15
            evidence.append("Exact location match")
        elif matched_location_tokens:
            score += 8
            evidence.append("Partial location match")

    # Domain type is recorded as evidence, but does not independently
    # increase relevance. A non-generic domain is not proof of legitimacy.
    if domain:
        if is_generic_domain(domain):
            evidence.append("Job aggregator/social domain")
        else:
            evidence.append("Non-generic domain; ownership not verified")

    # Apply one penalty only, even if multiple broad-path patterns match.
    if is_search_page(url):
        score -= 20
        evidence.append("Generic search/listing page penalty")

    score = max(0, min(score, 100))

    if score >= 70:
        classification = "high_candidate"
    elif score >= 40:
        classification = "medium_candidate"
    else:
        classification = "low_candidate"

    return {
        "title": title,
        "url": url,
        "snippet": snippet,
        "domain": domain,
        "validation_score": score,
        "candidate_classification": classification,
        "evidence": evidence,
        "verification_status": "not_verified",
    }


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Input file not found: {INPUT_FILE}")
        return

    jobs = load_json(INPUT_FILE)

    if not isinstance(jobs, list):
        raise ValueError("Expected a list of job source records.")

    validated_jobs = []

    print(f"Validating candidates for {len(jobs)} jobs...\n")

    for index, job in enumerate(jobs, start=1):
        details = job.get("extracted_details") or {}
        candidates = job.get("candidate_sources") or []

        print(f"[{index}/{len(jobs)}] {details.get('job_title')}")

        unique_candidates = deduplicate_candidates(candidates)

        evaluated = [
            evaluate_candidate(candidate, details)
            for candidate in unique_candidates
        ]

        evaluated.sort(
            key=lambda candidate: candidate["validation_score"],
            reverse=True,
        )

        for candidate in evaluated[:3]:
            print(
                f"{candidate['validation_score']} | "
                f"{candidate['candidate_classification']} | "
                f"{candidate['title']}"
            )

        validated_jobs.append({
            "original_job": job.get("original_job"),
            "extracted_details": details,
            "search_query": job.get("search_query"),
            "candidate_sources": evaluated,
            "source_status": "candidates_ranked_not_verified",
        })

        print("-" * 60)

    save_json(OUTPUT_FILE, validated_jobs)

    print("\nVALIDATION COMPLETED")
    print(f"Jobs processed: {len(validated_jobs)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
