
import ollama

MODEL = "qwen2.5:3b"


def generate_job_email(job_description, recruiter_email, candidate_profile):

    prompt = f"""
You are a professional job outreach email assistant.

Create a concise and professional email to a recruiter.

Candidate profile:
{candidate_profile}

Recruiter email:
{recruiter_email}

Job description:
{job_description}

Requirements:
- Write a professional subject.
- Write a concise email body.
- Mention relevant skills matching the job.
- Do not invent experience or achievements.
- Express interest in the opportunity.
- Mention that the resume is attached.

Return exactly this format:

SUBJECT: ...

BODY:
...
"""

    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}]
    )

    return response["message"]["content"]


def generate_linkedin_dm(job_description, candidate_profile):

    prompt = f"""
You are a professional LinkedIn job outreach assistant.

Write a concise LinkedIn direct message in response
to a recruiter who explicitly invited candidates to DM them.

Candidate profile:
{candidate_profile}

Job description:
{job_description}

Requirements:
- Keep the message under 100 words.
- Start with a professional greeting.
- Express interest in the specific opportunity.
- Mention relevant matching skills.
- Briefly introduce the candidate.
- Mention that the resume is attached.
- Do not invent experience or achievements.
- Do not include an email subject.
- Return only the message body.
"""

    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}]
    )

    return response["message"]["content"].strip()
