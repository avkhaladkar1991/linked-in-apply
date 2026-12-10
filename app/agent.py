
import json
from pathlib import Path
from urllib.parse import urlparse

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


def get_source_approved_jobs(jobs):
    """
    Return only jobs explicitly approved with a verified original source URL.
    The approval file is keyed by each job's original discovery link.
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
        parsed_url = urlparse(
            verified_url if isinstance(verified_url, str) else ""
        )

        if (
            parsed_url.scheme not in ("http", "https")
            or not parsed_url.netloc
            or parsed_url.hostname == "news.google.com"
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

    print("\nReview candidate sources in:")
    print("data/targeted_job_sources.json")

    # Step 4: Require human verification of original job sources
    approved_source_jobs = get_source_approved_jobs(jobs)

    if not approved_source_jobs:
        print("\nNo jobs have approved, verified original sources.")
        print("Review candidate URLs in data/targeted_job_sources.json.")
        print("Add manually verified URLs to data/source_approvals.json.")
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
