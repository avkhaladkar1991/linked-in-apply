from pathlib import Path

from app.gmail.email_generator import generate_job_email
from app.gmail.email_sender import send_email


PROJECT_DIR = Path(__file__).resolve().parent.parent
RESUME_DIR = PROJECT_DIR / "resume"


def get_resume():
    resumes = list(RESUME_DIR.glob("*.pdf"))

    if not resumes:
        print("No resume PDF found in resume folder.")
        return None

    if len(resumes) == 1:
        return resumes[0]

    print("\nAvailable resumes:")
    for i, resume in enumerate(resumes, start=1):
        print(f"{i}. {resume.name}")

    choice = input("Select resume number: ").strip()

    try:
        return resumes[int(choice) - 1]
    except (ValueError, IndexError):
        print("Invalid selection.")
        return None


def parse_email(generated_text):
    subject = ""
    body = ""

    lines = generated_text.splitlines()

    body_started = False

    for line in lines:
        stripped = line.strip()

        if stripped.upper().startswith("SUBJECT:"):
            subject = stripped.split(":", 1)[1].strip()

        elif stripped.upper() == "BODY:" or stripped.lower() == "body:":
            body_started = True

        elif body_started:
            body += line + "\n"

    # Fallback in case the model uses a different format
    if not subject or not body.strip():
        return None, None

    return subject, body.strip()


def main():

    print("\nAI JOB OUTREACH AGENT")
    print("-" * 30)

    recruiter_email = input("Recruiter email: ").strip()
    company_name = input("Company name: ").strip()

    print("\nPaste the job description.")
    print("Type END on a separate line when finished.\n")

    job_description_lines = []

    while True:
        line = input()

        if line.strip().upper() == "END":
            break

        job_description_lines.append(line)

    job_description = "\n".join(job_description_lines)

    candidate_profile = """
    DevOps Engineer with 8+ years of experience.

    Skills:
    GCP, Kubernetes, Terraform, Jenkins, Ansible,
    Linux, Docker, CI/CD and infrastructure automation.

    Experience with AI-assisted incident troubleshooting
    and local LLM-based proof of concepts.
    """

    print("\nGenerating personalized email using Ollama...\n")

    generated_email = generate_job_email(
        job_description=job_description,
        recruiter_email=recruiter_email,
        candidate_profile=candidate_profile
    )

    subject, body = parse_email(generated_email)

    if not subject or not body:
        print("Could not parse the generated email.")
        print("\nRaw AI response:\n")
        print(generated_email)
        return

    # Replace basic placeholders
    body = body.replace("[Recruiter's Name]", "Hiring Team")
    body = body.replace("[Company Name]", company_name)
    body = body.replace("[Your Name]", "Akshay")
    body = body.replace("[Your Contact Information]", "")

    resume_path = get_resume()

    if not resume_path:
        print("Resume selection failed. Email cancelled.")
        return

    print("\n" + "=" * 50)
    print("EMAIL PREVIEW")
    print("=" * 50)

    print(f"\nTo: {recruiter_email}")
    print(f"Company: {company_name}")
    print(f"Subject: {subject}")
    print(f"Resume: {resume_path.name}")

    print("\nBody:\n")
    print(body)

    print("\n" + "=" * 50)

    approval = input("\nSend this email? (yes/no): ").strip().lower()

    if approval != "yes":
        print("Email cancelled.")
        return

    send_email(
        to_email=recruiter_email,
        subject=subject,
        body=body,
        resume_path=str(resume_path)
    )


if __name__ == "__main__":
    main()