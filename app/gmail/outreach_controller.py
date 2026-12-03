
import json
import re
from pathlib import Path

from app.gmail.email_sender import send_email

APPROVED_FILE = "data/approved_outreach.json"
CONTACT_FILE = "data/recruiter_details_enriched.json"
EMAIL_CANDIDATES_FILE = "data/email_contact_candidates.json"
SENT_LOG_FILE = "data/outreach_sent_log.json"
LINKEDIN_QUEUE_FILE = "data/linkedin_outreach_queue.json"
RESUME_FILE = "resume/Akshay_Khaladkar_Resume.pdf"

EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)


def load_json(path, default=None):
    path = Path(path)

    if not path.exists():
        return default if default is not None else []

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def parse_email_draft(draft):
    lines = draft.splitlines()

    subject = ""
    body_lines = []

    for line in lines:
        if line.lower().startswith("subject:"):
            subject = line.split(":", 1)[1].strip()
        else:
            body_lines.append(line)

    body = "\n".join(body_lines).strip()

    return subject, body


def get_short_job_title(job_title):
    title = job_title.lower()

    role_patterns = [
        "senior devops engineer",
        "devops engineer",
        "senior site reliability engineer",
        "site reliability engineer",
        "cloud engineer",
        "platform engineer",
    ]

    role = next(
        (r.title() for r in role_patterns if r in title),
        "DevOps opportunity",
    )

    company_match = re.search(r"\bat\s+([A-Za-z0-9]+)", job_title)

    company = company_match.group(1) if company_match else ""

    if company:
        return f"{role} role at {company}"

    return role


def find_contact_email(contact):
    email = contact.get("email", "")

    if email and EMAIL_PATTERN.fullmatch(email.strip()):
        return email.strip()

    text = contact.get("snippet", "")

    match = EMAIL_PATTERN.search(text)

    if match:
        return match.group(0)

    return None


def find_job_record(records, job_link, job_title):
    return next(
        (
            item for item in records
            if item.get("job_link") == job_link
            or item.get("job_title") == job_title
        ),
        None,
    )



def has_explicit_linkedin_dm_invitation(job_search_record):
    """
    Return True only when captured public search text explicitly
    invites candidates to send a direct LinkedIn message.
    """
    invitation_patterns = [
        r"\bdm me\b",
        r"\bdirect message me\b",
        r"\bmessage me on linkedin\b",
        r"\bsend me (a )?dm\b",
        r"\breach out to me via linkedin\b",
        r"\bcontact me via linkedin message\b",
    ]

    if not job_search_record:
        return False

    text_parts = []

    for search in job_search_record.get("recruiter_search_results", []):
        for result in search.get("search_results", []):
            text_parts.extend([
                result.get("title", ""),
                result.get("snippet", ""),
            ])

    combined_text = " ".join(text_parts)

    return any(
        re.search(pattern, combined_text, re.IGNORECASE)
        for pattern in invitation_patterns
    )


def extract_name_from_source(title):
    if not title:
        return None

    cleaned = re.split(
        r"\s*(?:Email\s*&\s*Phone Number|Email|Phone Number|\|)\s*",
        title,
        flags=re.IGNORECASE,
    )[0].strip()

    excluded = {
        "talent acquisition",
        "recruiter",
        "nearform",
        "talent acquisition specialist at nearform",
    }

    if cleaned and cleaned.lower() not in excluded:
        return cleaned

    return None


def build_email_contacts(email_job, enriched_job):
    contacts = []
    seen_emails = set()

    # Primary source: prioritized email candidates
    for candidate in (email_job or {}).get("email_candidates", []):

        email = candidate.get("email", "").strip().lower()

        if not email or not EMAIL_PATTERN.fullmatch(email):
            continue

        if email in seen_emails:
            continue

        seen_emails.add(email)

        name = extract_name_from_source(
            candidate.get("source_title", "")
        )

        contacts.append({
            "name": name or "Contact",
            "email": email,
            "contact_type": candidate.get(
                "contact_type", "unknown"
            ),
            "verification_status": candidate.get(
                "verification_status", "unverified"
            ),
            "source_title": candidate.get("source_title"),
            "source_link": candidate.get("source_link"),
            "source_snippet": candidate.get("source_snippet"),
        })

    # Secondary source: recruiter enrichment
    for contact in (enriched_job or {}).get("potential_contacts", []):

        email = find_contact_email(contact)

        if not email:
            continue

        email = email.lower()

        if email in seen_emails:
            continue

        seen_emails.add(email)

        contacts.append({
            "name": contact.get("name", "Recruiter"),
            "email": email,
            "contact_type": "recruiter_enrichment",
            "verification_status": "unverified",
            "source_title": contact.get("title"),
            "source_link": contact.get("profile_url"),
            "source_snippet": contact.get("snippet"),
        })

    # Prefer individual-looking addresses over generic inboxes
    generic_prefixes = {
        "hello",
        "info",
        "contact",
        "careers",
        "jobs",
        "support",
        "hr",
        "recruitment",
        "talent",
        "admin",
    }

    def contact_priority(contact):
        prefix = contact["email"].split("@")[0].lower()

        if prefix in generic_prefixes:
            return 2

        if contact.get("name") != "Contact":
            return 0

        return 1

    contacts.sort(key=contact_priority)

    return contacts


def get_job_sent_record(sent_log, job_link):
    return [
        item for item in sent_log
        if item.get("job_link") == job_link
        and item.get("sent") is True
    ]


def main():

    approved_jobs = load_json(APPROVED_FILE)
    enriched_jobs = load_json(CONTACT_FILE, [])
    email_candidate_jobs = load_json(
        EMAIL_CANDIDATES_FILE, []
    )
    public_search_jobs = load_json(
        "data/public_search_results.json", []
    )

    if not approved_jobs:
        print("No approved jobs found.")
        return

    sent_log = load_json(SENT_LOG_FILE, [])
    linkedin_queue = load_json(LINKEDIN_QUEUE_FILE, [])

    resume_path = Path(RESUME_FILE)

    if not resume_path.is_file():
        print(f"Resume not found: {RESUME_FILE}")
        return

    for job in approved_jobs:

        job_title = job.get("job_title", "")
        job_link = job.get("job_link", "")

        print("\n" + "=" * 70)
        print("JOB:", job_title)
        print("=" * 70)

        # Skip jobs with previous recorded successful outreach
        previous_sends = get_job_sent_record(
            sent_log, job_link
        )

        if previous_sends:
            print(
                "Outreach already recorded for this job. "
                "Skipping to prevent duplicate outreach."
            )

            for item in previous_sends:
                print("Previously contacted:", item.get("email"))

            continue

        enriched_job = find_job_record(
            enriched_jobs, job_link, job_title
        )

        email_job = find_job_record(
            email_candidate_jobs, job_link, job_title
        )

        public_search_job = find_job_record(
            public_search_jobs, job_link, job_title
        )

        email_contacts = build_email_contacts(
            email_job, enriched_job
        )

        draft = job.get("email_draft", "")

        subject, body = parse_email_draft(draft)

        if not subject or not body:
            print(
                "Email draft could not be parsed. "
                "Skipping email outreach for this job."
            )
            email_contacts = []

        # EMAIL OUTREACH
        if email_contacts:

            print("\nEMAIL CANDIDATES")
            print("-" * 70)

            for index, contact in enumerate(email_contacts, start=1):
                print(
                    f"{index}. {contact['email']} "
                    f"| Name: {contact['name']} "
                    f"| Type: {contact['contact_type']} "
                    f"| Verification: {contact['verification_status']}"
                )
                print(f"   Source: {contact.get('source_title')}")
                print(f"   URL: {contact.get('source_link')}")

            print("\nOnly ONE recipient can be selected for this job.")

            choice = input(
                "Select recipient number (0 = skip): "
            ).strip()

            if choice.isdigit():
                choice = int(choice)

                if 1 <= choice <= len(email_contacts):

                    contact = email_contacts[choice - 1]
                    recruiter_name = contact.get("name", "Contact")
                    recruiter_email = contact.get("email")

                    personalized_body = body

                    if recruiter_name != "Contact":
                        personalized_body = body.replace(
                            "Hello,",
                            f"Hello {recruiter_name},",
                            1
                        )

                    print("\nEMAIL PREVIEW")
                    print("-" * 70)
                    print("Recipient:", recruiter_name)
                    print("Email:", recruiter_email)
                    print("Contact type:", contact.get("contact_type"))
                    print("Verification:", contact.get("verification_status"))
                    print("Source:", contact.get("source_title"))
                    print("Source link:", contact.get("source_link"))
                    print("Subject:", subject)
                    print("Attachment:", resume_path)
                    print("\nBody:\n", personalized_body)
                    print("-" * 70)

                    confirm = input(
                        "Send this email with resume? (yes/no): "
                    ).strip().lower()

                    if confirm == "yes":
                        send_email(
                            to_email=recruiter_email,
                            subject=subject,
                            body=personalized_body,
                            resume_path=str(resume_path),
                        )

                        sent_log.append({
                            "job_title": job_title,
                            "job_link": job_link,
                            "recruiter_name": recruiter_name,
                            "email": recruiter_email,
                            "source": contact.get("source_link"),
                            "sent": True,
                        })

                        save_json(SENT_LOG_FILE, sent_log)
                        print("Email send operation completed.")
                    else:
                        print("Email not sent.")
                else:
                    print("Invalid selection. Skipping email.")
            else:
                print("Invalid selection. Skipping email.")

        else:
            print("No email candidates available.")

        # LINKEDIN OUTREACH - INDEPENDENT OF EMAIL
        if has_explicit_linkedin_dm_invitation(public_search_job):

            linkedin_contacts = (
                enriched_job or {}
            ).get("potential_contacts", [])

            if not linkedin_contacts:
                print(
                    "Explicit LinkedIn DM invitation found, "
                    "but no recruiter profile is available."
                )

            for contact in linkedin_contacts:

                recruiter_name = contact.get(
                    "name", "Recruiter"
                )

                profile_url = contact.get(
                    "profile_url", ""
                )

                if not profile_url:
                    continue

                short_job_title = get_short_job_title(job_title)

                linkedin_item = {
                    "job_title": job_title,
                    "job_link": job_link,
                    "recruiter_name": recruiter_name,
                    "linkedin_profile": profile_url,
                    "message": (
                        f"Hi {recruiter_name},\n\n"
                        f"I came across the {short_job_title} "
                        "and would be interested in discussing "
                        "the role.\n\n"
                        "My experience includes cloud "
                        "infrastructure, DevOps, CI/CD, AWS, "
                        "Terraform and Kubernetes. I would be "
                        "happy to share my resume and discuss "
                        "how I could contribute.\n\n"
                        "Thank you!"
                    ),
                    "resume_path": str(resume_path),
                    "status": "pending_manual_review",
                }

                existing = any(
                    item.get("job_link") == job_link
                    and item.get("linkedin_profile") == profile_url
                    for item in linkedin_queue
                )

                if existing:
                    print(
                        "LinkedIn outreach already queued."
                    )
                    continue

                linkedin_queue.append(linkedin_item)

                print("\nLINKEDIN OUTREACH PREPARED")
                print("-" * 50)
                print("Recruiter:", recruiter_name)
                print("Profile:", profile_url)
                print("Message:\n", linkedin_item["message"])
                print("Resume:", resume_path)
                print("Status: Pending manual review")
                print("-" * 50)

                print(
                    "Message queued for manual sending. "
                    "Attach the resume manually."
                )

        else:
            print(
                "No explicit LinkedIn DM invitation found. "
                "Skipping LinkedIn outreach."
            )

    save_json(LINKEDIN_QUEUE_FILE, linkedin_queue)
    save_json(SENT_LOG_FILE, sent_log)

    print("\nOutreach controller completed.")


if __name__ == "__main__":
    main()
