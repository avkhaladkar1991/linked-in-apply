import json
from pathlib import Path

from app.analysis.job_validator import validate_job

input_file = Path("data/shortlisted_jobs.json")

with input_file.open("r", encoding="utf-8") as file:
    jobs = json.load(file)

print("\nJOB VALIDATION RESULTS")
print("=" * 80)

for index, job in enumerate(jobs, start=1):
    result = validate_job(job)

    print(f"\n{index}. {job.get('title', 'Unknown title')}")
    print(f"Status: {result['status'].upper()}")
    print(f"Reason: {result['reason']}")
