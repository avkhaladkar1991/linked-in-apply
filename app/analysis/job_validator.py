
import re

EDUCATIONAL_KEYWORDS = [
    "mastering",
    "quick reference guide",
    "tutorial",
    "how to",
    "learn devops",
    "complete guide",
    "learning journey",
    "course",
    "certification preparation",
]

PROMOTIONAL_KEYWORDS = [
    "follow me for jobs",
    "follow me for daily job updates",
    "follow for jobs",
    "follow for daily job updates",
    "follow bharath kumar",
    "related #jobs",
]

NON_VACANCY_KEYWORDS = [
    "open to work",
    "actively looking for opportunities",
    "looking for a job",
    "seeking new opportunities",
    "i am looking for opportunities",
    "available for opportunities",
]

VACANCY_KEYWORDS = [
    "hiring",
    "job opening",
    "job openings",
    "vacancy",
    "vacancies",
    "apply",
    "recruit",
    "we are looking for",
    "we're looking for",
    "looking for an experienced",
    "looking for a skilled",
    "join our team",
    "join our engineering team",
    "immediate opportunity",
    "open position",
    "career opportunity",
    "seeking an experienced",
    "seeking a skilled",
    "now accepting applications",
    "applications are open",
    "send your resume",
    "share your resume",
    "apply now",
    "interested candidates",
]

JOB_ROLE_KEYWORDS = [
    "devops engineer",
    "platform engineer",
    "site reliability engineer",
    "sre",
    "cloud engineer",
    "cloud architect",
    "infrastructure engineer",
    "mlops engineer",
    "kubernetes engineer",
    "automation engineer",
    "linux engineer",
    "systems engineer",
]

RECRUITMENT_ACTION_KEYWORDS = [
    "apply",
    "send your resume",
    "share your resume",
    "send me your cv",
    "email your resume",
    "contact me",
    "dm me",
    "direct message",
    "interested candidates",
    "job id",
]


def contains_keyword(text, keywords):
    return any(keyword in text for keyword in keywords)


def validate_job(job):
    title = job.get("title", "")
    description = (
        job.get("page_description")
        or job.get("description")
        or ""
    )

    text = re.sub(
        r"\s+",
        " ",
        f"{title} {description}"
    ).strip().lower()

    if not text:
        return {
            "status": "review",
            "reason": "Missing job content",
        }

    # Reject educational content.
    if contains_keyword(text, EDUCATIONAL_KEYWORDS):
        return {
            "status": "rejected",
            "reason": "Educational content",
        }

    # Reject promotional content.
    if contains_keyword(text, PROMOTIONAL_KEYWORDS):
        return {
            "status": "rejected",
            "reason": "Promotional content",
        }

    # Reject candidates looking for employment.
    if contains_keyword(text, NON_VACANCY_KEYWORDS):
        return {
            "status": "rejected",
            "reason": "Candidate seeking employment, not advertising a vacancy",
        }

    has_vacancy_signal = contains_keyword(
        text,
        VACANCY_KEYWORDS,
    )

    has_job_role = contains_keyword(
        text,
        JOB_ROLE_KEYWORDS,
    )

    has_recruitment_action = contains_keyword(
        text,
        RECRUITMENT_ACTION_KEYWORDS,
    )

    if has_vacancy_signal and has_job_role:
        return {
            "status": "accepted",
            "reason": "Job role and vacancy indicators found",
        }

    if has_job_role and has_recruitment_action:
        return {
            "status": "accepted",
            "reason": "Job role and recruitment action found",
        }

    if has_job_role:
        return {
            "status": "review",
            "reason": "Job role found but vacancy not confirmed",
        }

    return {
        "status": "review",
        "reason": "No sufficient job role and vacancy evidence",
    }
