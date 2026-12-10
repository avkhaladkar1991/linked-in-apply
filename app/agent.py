
import json
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from dotenv import load_dotenv

# Load .env before importing modules that initialize API clients.
load_dotenv()

from app.analysis.job_filter import filter_jobs
from app.extraction.job_details_extractor import main as extract_job_details
from app.contacts.targeted_source_finder import main as find_targeted_sources
from app.outreach.draft_generator import main as generate_drafts
from app.approval.approve_drafts import main as approve_drafts
from app.contacts.contact_discovery import main as discover_contacts
from app.contacts.outreach_channel_detector import main as detect_channels
from app.contacts.public_search import main as search_public_contacts


DATA_DIR = Path("data")
APPROVED_FILE = DATA_DIR / "approved_outreach.json"
SOURCE_APPROVALS_FILE = DATA_DIR / "source_approvals.json"
DRAFTS_FILE = DATA_DIR / "outreach_drafts.json"


def load_json(path):
    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _canonical_url(url):
    """Normalize harmless tracking differences before matching URLs."""
    parsed = urlparse(url if isinstance(url, str) else "")
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return ""
    host = parsed.hostname.lower().removeprefix("www.")
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), host, path, "", "", ""))


def _candidate_is_auto_approvable(candidate, details):
    """
    Auto-approve only strong, direct job-detail candidates.

    Search relevance is not equivalent to verification. Third-party listings,
    ambiguous company names, generic pages and low-confidence matches remain
    in manual review.
    """
    from app.contacts.targeted_source_finder import (
        is_generic_search_page,
        is_generic_result_title,
        is_relevant_job_title,
        has_company_match,
        company_match_tokens,
    )

    url = candidate.get("url")
    parsed = urlparse(url if isinstance(url, str) else "")
    host = (parsed.hostname or "").lower().removeprefix("www.")

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "invalid_url"

    if parsed.username or parsed.password:
        return False, "credentials_in_url"

    if is_generic_search_page(url) or is_generic_result_title(candidate.get("title")):
        return False, "generic_page_or_title"

    company = str(details.get("company") or "").strip()
    role = str(details.get("job_title") or "").strip()
    score = candidate.get("relevance_score", 0)

    try:
        score = float(score)
    except (TypeError, ValueError):
        return False, "invalid_relevance_score"

    if score < AUTO_APPROVAL_MIN_SCORE:
        return False, "relevance_below_threshold"

    if not company or not role:
        return False, "missing_company_or_role"

    # Require the employer to match and a role match in the actual result title.
    if not has_company_match(candidate, company):
        return False, "company_mismatch"

    if not is_relevant_job_title(candidate.get("title", ""), role):
        return False, "job_title_mismatch"

    # A possible employer-owned host is a heuristic only. Require multiple
    # distinctive employer tokens to occur in the hostname before auto-pass.
    tokens = company_match_tokens(company)
    host_tokens = set(re.findall(r"[a-z0-9]+", host))
    if len(tokens) < 2 or len(tokens.intersection(host_tokens)) < 2:
        return False, "not_confident_company_owned_domain"

    return True, "strict_company_domain_role_match"


def auto_approve_source_jobs(jobs, source_records):
    """
    Build source approvals automatically for strict matches only.
    Persist approved URL mapping for audit; rejected records are retained
    as manual-review candidates and are never treated as verified.
    """
    approvals = load_json(SOURCE_APPROVALS_FILE)
    if not isinstance(approvals, dict):
        approvals = {}

    by_discovery_link = {}
    for record in source_records:
        original = record.get("original_job") or {}
        link = original.get("link")
        if link:
            by_discovery_link[link] = record

    approved_jobs = []
    manual_review = 0

    for job in jobs:
        discovery_link = job.get("link")
        record = by_discovery_link.get(discovery_link)
        if not record:
            manual_review += 1
            continue

        details = record.get("extracted_details") or {}
        candidates = record.get("candidate_sources") or []
        approved_candidate = None

        for candidate in candidates:
            accepted, reason = _candidate_is_auto_approvable(candidate, details)
            if accepted:
                approved_candidate = candidate
                break

        if not approved_candidate:
            manual_review += 1
            continue

        verified_url = approved_candidate["url"]
        approvals[discovery_link] = {
            "approved": True,
            "verified_source_url": verified_url,
            "approval_mode": "rule_based_auto_approval",
            "approval_reason": "strict_company_domain_role_match",
            "relevance_score": approved_candidate.get("relevance_score"),
            "candidate_title": approved_candidate.get("title"),
        }

        approved_job = dict(job)
        approved_job["discovery_link"] = discovery_link
        approved_job["link"] = verified_url
        approved_jobs.append(approved_job)

    save_json(SOURCE_APPROVALS_FILE, approvals)
    print(f"Auto-approved source matches: {len(approved_jobs)}")
    print(f"Source matches requiring manual review: {manual_review}")
    return approved_jobs


AUTO_APPROVAL_MIN_SCORE = 0.80


def get_source_approved_jobs(jobs):
    """
    Return jobs approved by strict auto-approval rules or an existing
    explicit manual approval, each with a valid HTTP(S) job URL.
    """
    approvals = load_json(SOURCE_APPROVALS_FILE)
    if not isinstance(approvals, dict):
        print("Source approvals file must contain a JSON object.")
        return []

    approved_jobs = []
    for job in jobs:
        discovery_link = job.get("link")
        approval = approvals.get(discovery_link)
        if not isinstance(approval, dict) or approval.get("approved") is not True:
            continue

        verified_url = approval.get("verified_source_url", "")
        parsed_url = urlparse(verified_url if isinstance(verified_url, str) else "")
        if (
            parsed_url.scheme not in ("http", "https")
            or not parsed_url.netloc
            or (parsed_url.hostname or "").lower() == "news.google.com"
        ):
            continue

        approved_job = dict(job)
        approved_job["discovery_link"] = discovery_link
        approved_job["link"] = verified_url
        approved_jobs.append(approved_job)
    return approved_jobs


def run_agent():
    print("\n" + "=" * 70)
    print("AI JOB OUTREACH AGENT")
    print("=" * 70)

    # Step 1: Discover and shortlist jobs
    print("\nStep 1: Discovering and filtering jobs...")
    jobs = filter_jobs()

    if not jobs:
        print("\nNo jobs met the matching threshold. Pipeline stopped.")
        return

    print(f"\nShortlisted jobs: {len(jobs)}")

    # Step 2: Extract job details using the local LLM
    print("\nStep 2: Extracting job details...")
    extract_job_details()

    extracted_file = DATA_DIR / "extracted_job_details.json"

    if not extracted_file.exists():
        print("\nJob details extraction output not found.")
        print("Pipeline stopped before source discovery.")
        return

    # Step 3: Find possible original job-posting sources
    print("\nStep 3: Searching for original job sources...")
    find_targeted_sources()

    targeted_sources_file = DATA_DIR / "targeted_job_sources.json"

    if not targeted_sources_file.exists():
        print("\nTargeted source discovery output not found.")
        print("Pipeline stopped before source approval.")
        return

    # Step 4: Automatically approve only strict company-domain/title matches.
    source_records = load_json(targeted_sources_file)
    if not isinstance(source_records, list):
        print("Targeted source output must be a JSON list.")
        return

    approved_source_jobs = auto_approve_source_jobs(jobs, source_records)
    approved_source_jobs = get_source_approved_jobs(approved_source_jobs)

    if not approved_source_jobs:
        print("\nNo sources passed the strict auto-approval rules.")
        print("Review remaining candidates in data/targeted_job_sources.json.")
        print("Pipeline stopped before draft generation.")
        return

    print(f"\nJobs with approved sources: {len(approved_source_jobs)}")

    # Step 5: Generate drafts only for source-approved jobs
    print("\nStep 5: Generating outreach drafts...")
    generate_drafts(approved_source_jobs)

    drafts = load_json(DRAFTS_FILE)

    if not drafts:
        print("\nNo drafts generated. Pipeline stopped.")
        return

    # Step 6: Human approval of outreach drafts
    print("\nStep 6: Reviewing outreach drafts...")
    approve_drafts()

    approved = load_json(APPROVED_FILE)

    if not approved:
        print("\nNo drafts approved. Pipeline stopped.")
        return

    print(f"\nApproved drafts: {len(approved)}")

    # Step 7: Generate recruiter search queries
    print("\nStep 7: Generating recruiter search queries...")
    discover_contacts()

    # Step 8: Detect outreach channels
    print("\nStep 8: Detecting outreach channels...")
    detect_channels()

    # Step 9: Optional public recruiter search
    decision = input(
        "\nRun public recruiter searches using SerpApi? (y/n): "
    ).strip().lower()

    if decision == "y":
        search_public_contacts()
    else:
        print("Public searches skipped.")

    print("\n" + "=" * 70)
    print("AGENT PIPELINE COMPLETED")
    print("=" * 70)


if __name__ == "__main__":
    run_agent()
