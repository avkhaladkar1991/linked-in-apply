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
- Do not invent experience.
- Do not invent achievements.
- Express interest in the opportunity.
- Mention that the resume is attached.
- Return the email in this format:

SUBJECT: ...

BODY:
...
"""

    response = ollama.chat(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response["message"]["content"]


if __name__ == "__main__":

    job_description = """
    We are hiring a Senior DevOps Engineer.

    Required skills:
    GCP, Kubernetes, Terraform, Jenkins and Ansible.
    """

    recruiter_email = "hr@example.com"

    candidate_profile = """
    DevOps Engineer with 8+ years of experience.
    Experienced in GCP, Terraform, Kubernetes,
    Jenkins, Ansible and infrastructure automation.
    """

    result = generate_job_email(
        job_description,
        recruiter_email,
        candidate_profile
    )


    print(result)