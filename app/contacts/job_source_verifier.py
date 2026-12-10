
import os
import json
import hashlib
import re
from pathlib import Path
from datetime import datetime

import serpapi


BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = BASE_DIR / "data" / "shortlisted_jobs.json"
OUTPUT_FILE = BASE_DIR / "data" / "verified_job_sources.json"
CACHE_FILE = BASE_DIR / "data" / "search_cache.json"
USAGE_FILE = BASE_DIR / "data" / "search_usage.json"

MONTHLY_LIMIT = 250
MAX_SEARCHES_PER_RUN = 20

api_key = os.getenv("SERPAPI_KEY")


def load_json(path, default):
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def current_month():
    return datetime.now().strftime("%Y-%m")


def clean_text(text):
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[^\w\s+#.-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_keywords(job):
    text = clean_text(
        job.get("title", "") + " " +
        job.get("description", "")
    )

    skills = job.get("matched_skills", [])

    words = text.split()

    # Use a shorter text fragment instead of the entire post
    short_text = " ".join(words[:18])

    # Add matched skills to help search relevance
    skill_text = " ".join(skills[:6])

    return f'{short_text} {skill_text}'.strip()


def get_query(job):
    keywords = extract_keywords(job)

    # Search focused on job listing rather than entire social post
    return f'"{keywords[:180]}" job hiring'


def search_google(query, cache, usage):

    cache_key = hashlib.sha256(query.encode()).hexdigest()

    if cache_key in cache:
        print("Using cached search.")
        return cache[cache_key], cache, usage

    month = current_month()

    if usage.get("month") != month:
        usage = {"month": month, "count": 0}

    if usage["count"] >= MONTHLY_LIMIT:
        print("Monthly API limit reached.")
        return None, cache, usage

    if usage["count"] >= MAX_SEARCHES_PER_RUN:
        print("Per-run search limit reached.")
        return None, cache, usage

    if not api_key:
        raise RuntimeError("SERPAPI_KEY is not configured.")

    client = serpapi.Client(api_key=api_key, timeout=20)

    print("Searching:", query)

    results = client.search({
        "engine": "google",
        "q": query,
        "gl": "in",
        "hl": "en"
    })

    organic_results = results.get("organic_results", [])

    cache[cache_key] = organic_results
    usage["count"] += 1

    save_json(CACHE_FILE, cache)
    save_json(USAGE_FILE, usage)

    return organic_results, cache, usage


def tokenize(text):
    text = clean_text(text).lower()

    stop_words = {
        "the", "a", "an", "and", "or", "for", "with",
        "in", "to", "of", "is", "are", "we", "our",
        "looking", "hiring", "job", "jobs", "role",
        "engineer", "engineering", "experience",
        "years", "you", "your", "this", "that",
        "from", "at", "by", "on", "it", "be"
    }

    return {
        word for word in text.split()
        if len(word) > 2 and word not in stop_words
    }


def evaluate_results(job, search_results):

    job_text = (
        job.get("title", "") + " " +
        job.get("description", "") + " " +
        " ".join(job.get("matched_skills", []))
    )

    job_tokens = tokenize(job_text)

    candidates = []

    for result in search_results or []:

        result_title = result.get("title", "")
        result_snippet = result.get("snippet", "")
        result_link = result.get("link", "")

        if not result_link:
            continue

        result_tokens = tokenize(
            result_title + " " + result_snippet
        )

        overlap = job_tokens.intersection(result_tokens)

        if not job_tokens:
            score = 0
        else:
            score = len(overlap) / len(job_tokens)

        candidates.append({
            "title": result_title,
            "url": result_link,
            "snippet": result_snippet,
            "matched_keywords": sorted(overlap),
            "relevance_score": round(score, 3)
        })

    candidates.sort(
        key=lambda x: x["relevance_score"],
        reverse=True
    )

    best = candidates[0] if candidates else None

    if best and best["relevance_score"] >= 0.25:
        status = "candidate_found_manual_review"
    else:
        status = "manual_review"

    return {
        "source_status": status,
        "candidate_source": best,
        "source_candidates": candidates[:5]
    }


def main():

    if not INPUT_FILE.exists():
        print("Shortlist file not found.")
        return

    jobs = load_json(INPUT_FILE, [])

    cache = load_json(CACHE_FILE, {})

    usage = load_json(USAGE_FILE, {
        "month": current_month(),
        "count": 0
    })

    if usage.get("month") != current_month():
        usage = {
            "month": current_month(),
            "count": 0
        }

    verified_jobs = []

    print(f"Loaded {len(jobs)} jobs.")
    print(f"Searches used this month: {usage['count']}")

    for index, job in enumerate(jobs):

        print(f"\nProcessing {index + 1}/{len(jobs)}")
        print("Job:", job.get("title", "")[:100])

        query = get_query(job)

        try:

            results, cache, usage = search_google(
                query, cache, usage
            )

            if results is None:

                verification = {
                    "source_status": "manual_review",
                    "candidate_source": None,
                    "source_candidates": []
                }

            else:

                verification = evaluate_results(
                    job, results
                )

        except Exception as e:

            print("Search error:", e)

            verification = {
                "source_status": "manual_review",
                "candidate_source": None,
                "source_candidates": [],
                "error": str(e)
            }

        job["source_verification"] = verification

        verified_jobs.append(job)

    save_json(OUTPUT_FILE, verified_jobs)

    print("\n===================================")
    print("Source candidate search completed.")
    print("Output:", OUTPUT_FILE)
    print("Searches used this month:", usage["count"])
    print("===================================")


if __name__ == "__main__":
    main()
