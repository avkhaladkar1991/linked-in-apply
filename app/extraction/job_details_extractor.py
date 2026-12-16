import json
import os
import requests

INPUT_FILE = "data/shortlisted_jobs.json"
OUTPUT_FILE = "data/extracted_job_details.json"
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:3b"


def extract_details(job):
    description = job.get("page_description") or job.get("description", "")
    job_text = f"""
Job Title/Headline: {job.get('title', '')}

Job Description:
{description}

Source URL:
{job.get('original_url') or job.get('link', '')}
"""
    prompt = f'''You are an expert job-post information extraction system.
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
Rules:
- Extract company and job title only when explicitly supported; never guess.
- Preserve seniority in the job title.
- Extract city/region and remote, hybrid or onsite details when present.
- Extract employment type only when stated.
- List concise technical skills, without duplicates or experience requirements.
- Extract recruiter name, email and LinkedIn profile only if explicitly present.
- Extract an application/original job URL only if explicitly present. Do not use the social post URL as the application URL automatically.
- Use null for unknown values and [] for no skills. Return JSON only, without markdown.
JOB POST:
{job_text}
'''
    response = requests.post(OLLAMA_URL, json={"model": MODEL, "prompt": prompt, "stream": False, "format": "json"}, timeout=180)
    response.raise_for_status()
    return json.loads(response.json()["response"])


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"Input file not found: {INPUT_FILE}")
        return []
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        jobs = json.load(f)
    extracted_jobs = []
    print(f"Extracting details from {len(jobs)} shortlisted jobs...\n")
    for index, job in enumerate(jobs, 1):
        print(f"[{index}/{len(jobs)}] {job.get('title', 'Unknown job')[:120]}")
        try:
            details = extract_details(job)
            extracted_jobs.append({"original_job": job, "extracted_details": details})
            print(f"Company: {details.get('company')} | Role: {details.get('job_title')} | Location: {details.get('location')}")
        except Exception as exc:
            print(f"Extraction failed: {exc}")
            extracted_jobs.append({"original_job": job, "extracted_details": None, "error": str(exc)})
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(extracted_jobs, f, indent=2, ensure_ascii=False)
    successful = sum(bool(j.get("extracted_details")) for j in extracted_jobs)
    print(f"\nEXTRACTION COMPLETED\nTotal jobs: {len(extracted_jobs)}\nSuccessfully extracted: {successful}\nFailed: {len(extracted_jobs) - successful}\nOutput file: {OUTPUT_FILE}")
    return extracted_jobs


if __name__ == "__main__":
    main()
