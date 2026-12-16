EDUCATIONAL_KEYWORDS = ["mastering", "quick reference guide", "tutorial", "how to", "learn devops", "complete guide"]
PROMOTIONAL_KEYWORDS = ["follow me for jobs", "follow me for daily job updates", "follow for jobs", "follow for daily job updates", "follow bharath kumar", "related #jobs"]
VACANCY_KEYWORDS = ["hiring", "job opening", "job openings", "vacancy", "vacancies", "apply", "recruit", "we are looking for", "we're looking for", "looking for an experienced", "looking for a skilled", "join our team", "join our engineering team", "immediate opportunity", "open position", "career opportunity", "seeking an experienced", "seeking a skilled", "now accepting applications", "applications are open", "devops engineer", "platform engineer", "site reliability engineer", "sre"]


def validate_job(job):
    title = job.get("title", "")
    description = job.get("page_description") or job.get("description") or ""
    text = f"{title} {description}".lower()
    if any(k in text for k in EDUCATIONAL_KEYWORDS):
        return {"status": "rejected", "reason": "Educational content"}
    if any(k in text for k in PROMOTIONAL_KEYWORDS):
        return {"status": "rejected", "reason": "Promotional content"}
    if not any(k in text for k in VACANCY_KEYWORDS):
        return {"status": "review", "reason": "No clear vacancy indicators"}
    return {"status": "accepted", "reason": "Potential job posting"}
