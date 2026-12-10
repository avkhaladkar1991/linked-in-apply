import json
import re
import urllib.request
from pathlib import Path

from app.outreach.draft_validator import validate_draft

INPUT_FILE = "data/shortlisted_jobs.json"
OUTPUT_FILE = "data/outreach_drafts.json"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:3b"

MAX_RETRIES = 2

CANDIDATE_PROFILE = """
I am a Senior DevOps Engineer with experience in:
Kubernetes, GKE, Docker, Terraform, Ansible, Jenkins, CI/CD,
AWS, GCP, Helm, Linux, Prometheus, Grafana and infrastructure automation.

I have experience with cloud infrastructure, automation, Kubernetes operations,
CI/CD pipelines, infrastructure as code, monitoring and troubleshooting.

I am also working on an AI-assisted DevOps incident troubleshooting
proof of concept using Python, LLM, RAG and Jenkins logs.
"""


def clean_draft_text(text):
    replacements = {
        r"\[Your Name\]": "Akshay",
        r"\[Your full name\]": "Akshay",
        r"\[Your Candidate Name\]": "Akshay",
        r"\[Your contact information\]": "",
        r"\[Company Name\]": "",
        r"\[Recruiter's name\]": "",
        r"\[Job posting URL\]": "",
    }

    for pattern, replacement in replacements.items():
        text = re.sub(
            pattern,
            replacement,
            text,
            flags=re.IGNORECASE
        )

    text = re.sub(r"\[insert.*?\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\[replace.*?\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def generate_email(job, previous_draft=None, feedback=None):
    title = job.get("title", "DevOps Engineer")
    matched_skills = job.get("matched_skills", [])
    job_link = job.get("link", "")

    retry_instructions = ""

    if previous_draft and feedback:
        retry_instructions = f"""
Previous draft:
{previous_draft}

Validation feedback:
{feedback}

Correct the issues in the previous draft.
"""

    prompt = f"""
You are a professional job outreach writing assistant.

Write a concise recruiter outreach email from the candidate's perspective.

Candidate profile:
{CANDIDATE_PROFILE}

Job title:
{title}

Relevant matched skills:
{', '.join(matched_skills)}

Job posting link:
{job_link}

{retry_instructions}

Requirements:
- Maximum 120 words.
- Include a subject line beginning with Subject:
- Begin with Hello, Hi, or Dear.
- Write from the candidate's perspective.
- Express interest in the role.
- Mention relevant technical skills naturally.
- Do not invent experience, skills, company information or recruiter names.
- Do not use placeholders.
- Do not include placeholder signatures.
- End with a professional closing and the name Akshay.
- Return only the email draft.
"""

    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result.get("response", "").strip()


def generate_validated_draft(job):
    previous_draft = None
    feedback = None

    for attempt in range(MAX_RETRIES + 1):
        email = generate_email(
            job,
            previous_draft=previous_draft,
            feedback=feedback
        )

        email = clean_draft_text(email)

        validation_input = {
            "email_draft": email
        }

        validation = validate_draft(validation_input)

        print(f"Validation attempt {attempt + 1}: {validation['status']}")

        if validation["status"] == "passed":
            return {
                "email": email,
                "validation": validation,
                "attempts": attempt + 1
            }

        previous_draft = email
        feedback = "; ".join(validation.get("issues", []))

    return {
        "email": previous_draft,
        "validation": validation,
        "attempts": MAX_RETRIES + 1
    }


def main(jobs=None):
    if jobs is None:
        with open(INPUT_FILE, "r", encoding="utf-8") as file:
            jobs = json.load(file)

    drafts = []

    print(f"Found {len(jobs)} shortlisted jobs.")

    for index, job in enumerate(jobs, start=1):
        print(f"\nGenerating draft {index}/{len(jobs)}...")
        print(f"Job: {job.get('title')}")

        try:
            result = generate_validated_draft(job)

            drafts.append({
                "job_title": job.get("title"),
                "job_link": job.get("link"),
                "rss_published_at": job.get("pubDate"),
                "match_percentage": job.get("match_percentage"),
                "matched_skills": job.get("matched_skills", []),
                "email_draft": result["email"],
                "quality_validation": result["validation"],
                "generation_attempts": result["attempts"],
                "approval_status": (
                    "pending"
                    if result["validation"]["status"] == "passed"
                    else "manual_review"
                )
            })

            print(f"Quality: {result['validation']['status']}")
            print(f"Attempts: {result['attempts']}")

        except Exception as error:
            print(f"Failed for job: {job.get('title')}")
            print(f"Error: {error}")

    Path("data").mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            drafts,
            file,
            indent=2,
            ensure_ascii=False
        )

    passed = sum(
        1 for draft in drafts
        if draft.get("quality_validation", {}).get("status") == "passed"
    )

    manual_review = len(drafts) - passed

    print("\n" + "=" * 60)
    print("OUTREACH DRAFT GENERATION SUMMARY")
    print("=" * 60)
    print(f"Total drafts generated : {len(drafts)}")
    print(f"Quality passed         : {passed}")
    print(f"Manual review         : {manual_review}")
    print(f"Saved to              : {OUTPUT_FILE}")
    print("=" * 60)


if __name__ == "__main__":
    main()