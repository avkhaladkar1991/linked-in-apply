EDUCATIONAL_KEYWORDS = [
    "mastering",
    "quick reference guide",
    "tutorial",
    "how to",
]

PROMOTIONAL_KEYWORDS = [
    "follow me for jobs",
    "follow me for daily job updates",
    "follow for jobs",
    "follow for daily job updates",
    "follow bharath kumar",
    "related #jobs",
]

VACANCY_KEYWORDS = [
    "hiring",
    "job opening",
    "job openings",
    "vacancy",
    "vacancies",
    "apply",
    "recruit",
    "devops engineer",
    "platform engineer",
    "site reliability engineer",
    "sre",
]


def validate_job(job):
    title = job.get("title", "")
    description = job.get("description", "")
    text = f"{title} {description}".lower()

    if any(keyword in text for keyword in EDUCATIONAL_KEYWORDS):
        return {
            "status": "rejected",
            "reason": "Educational content",
        }

    if any(keyword in text for keyword in PROMOTIONAL_KEYWORDS):
        return {
            "status": "rejected",
            "reason": "Promotional content",
        }

    if not any(keyword in text for keyword in VACANCY_KEYWORDS):
        return {
            "status": "review",
            "reason": "No clear vacancy indicators",
        }

    return {
        "status": "accepted",
        "reason": "Potential job posting",
    }
