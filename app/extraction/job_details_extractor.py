
import json
import os
import requests

INPUT_FILE = "data/shortlisted_jobs.json"
OUTPUT_FILE = "data/extracted_job_details.json"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:3b"


def extract_details(job):
    job_text = f"""
    Job Title/Headline: {job.get('title', '')}

    Job Description:
    {job.get('description', '')}

    Source URL:
    {job.get('link', '')}
    """

    prompt = f"""
You are an expert job-post information extraction system.

Analyze the complete job post carefully and extract structured information.

Return ONLY valid JSON in this exact structure:
{{
  "company": null,
  "job_title": null,
  "location": null,
  "employment_type": null,
  "required_skills": [],
  "recruiter_name": null,
  "recruiter_email": null,
  "recruiter_linkedin": null,
  "original_job_url": null
}}

EXTRACTION RULES:

COMPANY:
- Search the entire post for the company name.
- Company names may appear in the headline, description, hiring announcement,
  signature, or application details.
- Extract the exact company name if explicitly mentioned.
- For example, if the post says "Barclays is hiring", company is "Barclays".
- If the post says "NVIDIA is Hiring", company is "NVIDIA".
- If it says "Intineri Infosol Pvt. Ltd. is looking for DevOps Engineers",
  company is "Intineri Infosol Pvt. Ltd.".
- Do not use LinkedIn as the company.
- Do not mistake a client's description for the recruiting company.
- Never guess a company name.
- Return null if the company cannot be identified.

JOB TITLE:
- Extract the actual job title.
- Remove promotional phrases such as "Hiring", "We are hiring",
  "Mass Hiring" and emojis.
- Preserve seniority, such as Senior or Lead.

LOCATION:
- Extract city, country or region when present.
- Preserve remote, hybrid or onsite information.
- Do not invent a location.

EMPLOYMENT TYPE:
- Extract full-time, part-time, contract or other explicitly stated type.
- Return null if missing.

REQUIRED SKILLS:
- Extract concise technical skills.
- Skills must be names, not complete sentences.
- Do not include experience requirements as skills.
- Avoid duplicate skills.
- Return an empty array if skills are not mentioned.

RECRUITER DETAILS:
- Extract recruiter name, email or LinkedIn profile only if explicitly present.
- Do not invent contact details.

ORIGINAL JOB URL:
- Extract a job application or original job URL if explicitly present.
- If no application URL is present, return null.
- Do not automatically use the social post URL as the application URL.

OUTPUT:
- Return JSON only.
- Use null for unknown values.
- Do not include markdown or explanations.

JOB POST:
{job_text}
"""

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "format": "json"
        },
        timeout=180
    )

    response.raise_for_status()

    result = response.json()["response"]

    return json.loads(result)


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Input file not found: {INPUT_FILE}")
        return

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    extracted_jobs = []

    print(f"Extracting details from {len(jobs)} shortlisted jobs...\n")

    for index, job in enumerate(jobs, start=1):
        title = job.get("title", "Unknown job")

        print(f"[{index}/{len(jobs)}] {title[:120]}")

        try:
            details = extract_details(job)

            extracted_jobs.append({
                "original_job": job,
                "extracted_details": details
            })

            print(f"Company: {details.get('company')}")
            print(f"Role: {details.get('job_title')}")
            print(f"Location: {details.get('location')}")
            print(f"Skills: {details.get('required_skills')}")
            print("-" * 60)

        except Exception as e:
            print(f"Extraction failed: {e}")

            extracted_jobs.append({
                "original_job": job,
                "extracted_details": None,
                "error": str(e)
            })

    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(
            extracted_jobs,
            f,
            indent=2,
            ensure_ascii=False
        )

    successful = sum(
        1 for job in extracted_jobs
        if job.get("extracted_details")
    )

    failed = len(extracted_jobs) - successful

    print("\n" + "=" * 60)
    print("EXTRACTION COMPLETED")
    print("=" * 60)
    print(f"Total jobs: {len(extracted_jobs)}")
    print(f"Successfully extracted: {successful}")
    print(f"Failed: {failed}")
    print(f"Output file: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
