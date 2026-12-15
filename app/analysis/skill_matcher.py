
import json
import re
from pathlib import Path

from pypdf import PdfReader


PROJECT_DIR = Path(__file__).resolve().parents[2]
RESUME_PATH = PROJECT_DIR / "resume" / "Akshay_Khaladkar_Resume.pdf"
INPUT_FILE = PROJECT_DIR / "data" / "validated_contacts.json"
OUTPUT_FILE = PROJECT_DIR / "data" / "skill_matched_jobs.json"

CANDIDATE_EXPERIENCE_YEARS = 8

MATCH_THRESHOLD = 60
MIN_JOB_SKILLS_FOR_SCORING = 5

ROLE_WEIGHT = 30
EXPERIENCE_WEIGHT = 20
SKILL_WEIGHT = 50


SKILL_ALIASES = {
    "gcp": ["gcp", "google cloud", "google cloud platform"],
    "aws": ["aws", "amazon web services"],
    "terraform": ["terraform"],
    "kubernetes": ["kubernetes", "k8s"],
    "docker": ["docker"],
    "helm": ["helm"],
    "jenkins": ["jenkins"],
    "gitlab": ["gitlab"],
    "github": ["github"],
    "argocd": ["argocd", "argo cd"],
    "ansible": ["ansible"],
    "ansible automation platform": [
        "ansible automation platform", "aap"
    ],
    "python": ["python"],
    "linux": ["linux"],
    "rhel": ["rhel", "red hat enterprise linux"],
    "windows server": ["windows server"],
    "f5": ["f5", "big-ip", "bigip"],
    "ssl": ["ssl", "tls"],
    "vpn": ["vpn"],
    "gcp load balancer": [
        "gcp load balancer", "google cloud load balancer"
    ],
    "aws cloudwatch": ["cloudwatch"],
    "aws s3": ["s3"],
    "aws iam": ["iam"],
    "infrastructure as code": ["infrastructure as code", "iac"],
    "ci/cd": [
        "ci/cd", "continuous integration", "continuous delivery"
    ],
    "gitops": ["gitops"],
    "patching": ["patching", "security patch"],
    "system hardening": ["system hardening", "hardening"],
    "vulnerability remediation": ["vulnerability remediation"],
    "rag": ["rag", "retrieval augmented generation",
            "retrieval-augmented generation"],
    "llm": ["llm", "large language model", "large language models"],
    "ai log analysis": ["ai-assisted log analysis", "log analysis"],
    "prometheus": ["prometheus"],
    "grafana": ["grafana"],
}


TARGET_ROLE_PATTERNS = {
    "DevOps": [
        r"\bdevops\b",
        r"\bdev ops\b",
    ],
    "SRE": [
        r"\bsre\b",
        r"\bsite reliability engineer\b",
        r"\bsite reliability engineering\b",
    ],
    "Platform Engineering": [
        r"\bplatform engineer\b",
        r"\bplatform engineering\b",
        r"\bplatform architect\b",
    ],
    "Cloud Engineering": [
        r"\bcloud engineer\b",
        r"\bcloud engineering\b",
        r"\bcloud platform engineer\b",
        r"\bcloud infrastructure engineer\b",
        r"\bcloud architect\b",
    ],
    "Infrastructure Engineering": [
        r"\binfrastructure engineer\b",
        r"\binfrastructure engineering\b",
        r"\binfrastructure automation engineer\b",
        r"\binfrastructure automation\b",
        r"\blinux automation engineer\b",
    ],
}


NETWORK_ROLE_PATTERN = re.compile(
    r"\b(network engineer|network engineering|"
    r"network security engineer|network administrator|"
    r"network devops engineer)\b",
    re.IGNORECASE,
)


JOB_SEEKER_PATTERNS = [
    r"\bopen to work\b",
    r"\bseeking new opportunities\b",
    r"\blooking for a new opportunity\b",
    r"\bactively looking for (?:a )?job\b",
    r"\bplease refer me\b",
    r"\blooking for referrals\b",
    r"\bavailable for opportunities\b",
]


MULTI_VACANCY_PATTERNS = [
    r"\bmultiple (?:positions|openings|vacancies|roles)\b",
    r"\bvarious (?:positions|roles|openings)\b",
    r"\bhiring for the following roles\b",
    r"\bopen positions include\b",
    r"\bwe are hiring for\b.{0,100}\band\b",
]


UNRELATED_ROLE_PATTERNS = [
    r"\bdata engineer\b",
    r"\bdata engineering\b",
    r"\bdata platform engineer\b",
    r"\bdatabase administrator\b",
    r"\bdatabase engineer\b",
    r"\boracle dba\b",
    r"\bsoftware developer\b",
    r"\bsoftware engineer\b",
    r"\bbackend engineer\b",
    r"\bfrontend engineer\b",
    r"\bfull stack engineer\b",
    r"\bguidewire software engineer\b",
]


INFRASTRUCTURE_INDICATORS = [
    "infrastructure",
    "cloud",
    "kubernetes",
    "k8s",
    "terraform",
    "ansible",
    "ci/cd",
    "continuous integration",
    "continuous delivery",
    "devops",
    "sre",
    "site reliability",
    "platform engineering",
    "automation",
    "aws",
    "gcp",
    "azure",
    "linux",
    "helm",
    "jenkins",
]


EXPERIENCE_PATTERNS = [
    re.compile(
        r"\b(\d{1,2})\s*[-–to]+\s*(\d{1,2})\s*\+?\s*years?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(\d{1,2})\s*\+\s*years?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bminimum\s+of\s+(\d{1,2})\s*years?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(\d{1,2})\s+years?\s+of\s+experience\b",
        re.IGNORECASE,
    ),
]


def extract_resume_text():
    if not RESUME_PATH.exists():
        raise FileNotFoundError(
            f"Resume not found: {RESUME_PATH}"
        )

    reader = PdfReader(str(RESUME_PATH))

    return "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    )


def detect_skills(text):
    text = text.lower()
    found = set()

    for skill, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            pattern = (
                r"(?<!\w)"
                + re.escape(alias)
                + r"(?!\w)"
            )

            if re.search(pattern, text):
                found.add(skill)
                break

    return found


def get_job_text(job):
    fields = [
        "page_description",
        "job_description",
        "page_content",
        "content",
        "text",
        "description",
    ]

    parts = []
    seen = set()

    for field in fields:
        value = job.get(field)

        if isinstance(value, str) and value.strip():
            cleaned = value.strip()

            if cleaned not in seen:
                parts.append(cleaned)
                seen.add(cleaned)

    return "\n".join(parts)


def get_post_text(job):
    fields = [
        "title",
        "page_title",
        "page_description",
        "description",
        "job_description",
        "page_content",
        "content",
        "text",
    ]

    return "\n".join(
        str(job.get(field, ""))
        for field in fields
        if isinstance(job.get(field), str)
    ).lower()


def is_job_seeker_post(job):
    text = get_post_text(job)

    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in JOB_SEEKER_PATTERNS
    )


def is_multi_vacancy_post(job):
    text = get_post_text(job)

    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in MULTI_VACANCY_PATTERNS
    )


def clean_title(value):
    if not isinstance(value, str):
        return ""

    value = value.strip()

    if not value or len(value) > 150:
        return ""

    if value.startswith("#"):
        return ""

    if value.count("#") >= 2:
        return ""

    return re.sub(r"\s+", " ", value).strip(" :-|")


def extract_job_title(job):
    """
    Prefer explicit job title fields and explicit hiring phrases.
    Do not treat long social posts or hashtags as job titles.
    """

    for field in [
        "job_title",
        "position_title",
        "vacancy_title",
        "role_title",
    ]:
        title = clean_title(job.get(field))

        if title:
            return title, "explicit_field"

    sources = [
        job.get("title", ""),
        job.get("page_description", ""),
        job.get("description", ""),
        job.get("page_title", ""),
    ]

    explicit_patterns = [
        r"(?:job\s*title|position|role)\s*[:\-]\s*"
        r"([^\n|.;]{5,120})",

        r"(?:we're hiring|we are hiring|currently hiring)"
        r"\s+(?:for\s+)?(?:an?\s+)?([^\n.!|]{5,120})",

        r"(?:hiring|looking for)\s+(?:an?\s+)?"
        r"([^\n.!|]{5,120})",
    ]

    for source in sources:
        if not isinstance(source, str):
            continue

        for pattern in explicit_patterns:
            match = re.search(
                pattern,
                source,
                re.IGNORECASE,
            )

            if match:
                title = clean_title(match.group(1))

                if title:
                    return title, "extracted_from_post"

    # Use short, clean titles only. Long LinkedIn snippets are
    # not reliable indicators of the actual vacancy.
    for field in ["title", "page_title"]:
        title = clean_title(job.get(field))

        if title and len(title.split()) <= 12:
            return title, "short_title_field"

    # Sometimes the first line of the description is the title.
    for field in ["page_description", "description"]:
        value = job.get(field, "")

        if not isinstance(value, str):
            continue

        first_line = value.splitlines()[0].strip()
        title = clean_title(first_line)

        if title and len(title.split()) <= 12:
            return title, "description_first_line"

    return "", "not_identified"


def classify_role(job):
    if is_job_seeker_post(job):
        return {
            "qualified": False,
            "category": "Excluded - Job seeker",
            "score": 0,
            "status": "excluded",
            "title": "",
            "reason": "Post appears to be from a job seeker, not an employer.",
        }

    title, title_source = extract_job_title(job)

    if not title:
        return {
            "qualified": False,
            "category": "Unclear role",
            "score": 0,
            "status": "manual_review",
            "title": "",
            "reason": "Could not reliably identify the actual job title.",
            "title_source": title_source,
        }

    title_lower = title.lower()

    if NETWORK_ROLE_PATTERN.search(title_lower):
        return {
            "qualified": False,
            "category": "Excluded - Network-focused",
            "score": 0,
            "status": "excluded",
            "title": title,
            "reason": "Primary position is network engineering.",
            "title_source": title_source,
        }

    matched_categories = []

    for category, patterns in TARGET_ROLE_PATTERNS.items():
        if any(
            re.search(pattern, title_lower, re.IGNORECASE)
            for pattern in patterns
        ):
            matched_categories.append(category)

    # Exclude clearly unrelated positions even if the post
    # happens to mention DevOps elsewhere.
    if any(
        re.search(pattern, title_lower, re.IGNORECASE)
        for pattern in UNRELATED_ROLE_PATTERNS
    ):
        return {
            "qualified": False,
            "category": "Excluded - Unrelated",
            "score": 0,
            "status": "excluded",
            "title": title,
            "reason": "Actual job title indicates an unrelated role.",
            "title_source": title_source,
        }

    if not matched_categories:
        return {
            "qualified": False,
            "category": "Other / Unrelated",
            "score": 0,
            "status": "excluded",
            "title": title,
            "reason": "Actual job title does not match target roles.",
            "title_source": title_source,
        }

    category = matched_categories[0]

    # Platform engineering can refer to software platforms,
    # data platforms, or infrastructure platforms.
    if category == "Platform Engineering":
        job_text = get_job_text(job).lower()

        has_infrastructure_focus = any(
            indicator in job_text
            for indicator in INFRASTRUCTURE_INDICATORS
        )

        if not has_infrastructure_focus:
            return {
                "qualified": False,
                "category": "Platform Engineering - Unclear",
                "score": 0,
                "status": "manual_review",
                "title": title,
                "reason": (
                    "Platform role found, but infrastructure "
                    "focus is not established."
                ),
                "title_source": title_source,
            }

    if is_multi_vacancy_post(job):
        return {
            "qualified": False,
            "category": category,
            "score": 100,
            "status": "manual_review",
            "title": title,
            "reason": (
                "Post appears to contain multiple vacancies. "
                "Confirm the specific position."
            ),
            "title_source": title_source,
        }

    return {
        "qualified": True,
        "category": category,
        "matched_categories": matched_categories,
        "score": 100,
        "status": "qualified",
        "title": title,
        "reason": "Actual job title matches a target role.",
        "title_source": title_source,
    }


def extract_required_experience(job_text):
    """
    Extract an experience requirement from job description text.
    """

    text = job_text[:5000]

    for pattern in EXPERIENCE_PATTERNS:
        match = pattern.search(text)

        if not match:
            continue

        groups = match.groups()

        if len(groups) == 2:
            return min(int(groups[0]), int(groups[1]))

        return int(groups[0])

    return None


def calculate_experience_match(job_text):
    required_years = extract_required_experience(job_text)

    if required_years is None:
        return {
            "candidate_years": CANDIDATE_EXPERIENCE_YEARS,
            "required_years": None,
            "score": 70,
            "status": "Not specified",
            "reason": "Job does not clearly specify experience.",
        }

    if required_years <= CANDIDATE_EXPERIENCE_YEARS:
        return {
            "candidate_years": CANDIDATE_EXPERIENCE_YEARS,
            "required_years": required_years,
            "score": 100,
            "status": "Compatible",
            "reason": "Candidate meets the minimum experience.",
        }

    if required_years <= CANDIDATE_EXPERIENCE_YEARS + 2:
        return {
            "candidate_years": CANDIDATE_EXPERIENCE_YEARS,
            "required_years": required_years,
            "score": 60,
            "status": "Stretch",
            "reason": "Role requires slightly more experience.",
        }

    return {
        "candidate_years": CANDIDATE_EXPERIENCE_YEARS,
        "required_years": required_years,
        "score": 20,
        "status": "Significant gap",
        "reason": "Role requires substantially more experience.",
    }


def extract_skill_requirements(job_text):
    """
    Separate mandatory and optional skills using section headings.
    If no recognizable mandatory section exists, use all detected
    skills in the job description.
    """

    text = job_text.lower()

    required_headings = [
        "required skills",
        "key skills required",
        "must-have",
        "must have",
        "mandatory skills",
        "technical skills required",
        "requirements",
        "qualifications",
    ]

    optional_headings = [
        "good to have",
        "nice to have",
        "preferred skills",
        "bonus skills",
        "desirable skills",
    ]

    def find_heading_position(headings):
        positions = [
            text.find(heading)
            for heading in headings
            if text.find(heading) >= 0
        ]

        return min(positions, default=-1)

    required_position = find_heading_position(required_headings)
    optional_position = find_heading_position(optional_headings)

    if required_position >= 0:
        required_text = text[required_position:]

        # Cut the mandatory section at the next optional heading.
        later_optional_positions = [
            text.find(heading, required_position + 1)
            for heading in optional_headings
            if text.find(heading, required_position + 1) >= 0
        ]

        if later_optional_positions:
            required_text = text[
                required_position:min(later_optional_positions)
            ]

    else:
        required_text = text

    optional_text = ""

    if optional_position >= 0:
        optional_text = text[optional_position:]

    required_skills = detect_skills(required_text)
    optional_skills = detect_skills(optional_text)

    if not required_skills:
        required_skills = detect_skills(text)
        optional_skills = set()

    optional_skills -= required_skills

    return required_skills, optional_skills


def calculate_skill_match(job_text, resume_skills):
    required_skills, optional_skills = extract_skill_requirements(
        job_text
    )

    matched = resume_skills.intersection(required_skills)
    missing = required_skills - resume_skills

    if not required_skills:
        return {
            "match_percentage": 0,
            "matched_skills": [],
            "missing_skills": [],
            "job_skills": [],
            "optional_skills": sorted(optional_skills),
            "evidence_sufficient": False,
            "reason": "No recognizable technical skills found.",
        }

    percentage = round(
        len(matched) / len(required_skills) * 100
    )

    evidence_sufficient = (
        len(required_skills) >= MIN_JOB_SKILLS_FOR_SCORING
    )

    return {
        "match_percentage": percentage,
        "matched_skills": sorted(matched),
        "missing_skills": sorted(missing),
        "job_skills": sorted(required_skills),
        "optional_skills": sorted(optional_skills),
        "evidence_sufficient": evidence_sufficient,
        "reason": (
            "Sufficient skill evidence."
            if evidence_sufficient
            else (
                f"Only {len(required_skills)} recognizable skills "
                f"found; minimum is {MIN_JOB_SKILLS_FOR_SCORING}."
            )
        ),
    }


def get_eligible_emails(job):
    eligible = []

    for item in job.get("validated_emails", []):
        if not isinstance(item, dict):
            continue

        if item.get("decision") == "eligible_for_manual_review":
            eligible.append(item)

    return eligible


def calculate_overall_score(role, experience, skills):
    return round(
        (role["score"] * ROLE_WEIGHT / 100)
        + (experience["score"] * EXPERIENCE_WEIGHT / 100)
        + (skills["match_percentage"] * SKILL_WEIGHT / 100)
    )


def determine_review_status(
    role,
    experience,
    skills,
    overall_score,
):
    if role["status"] == "excluded":
        return "excluded", role["reason"]

    if role["status"] == "manual_review":
        return "manual_review", role["reason"]

    if not skills["evidence_sufficient"]:
        return "manual_review", skills["reason"]

    if experience["status"] == "Significant gap":
        return "manual_review", experience["reason"]

    if overall_score >= MATCH_THRESHOLD:
        return "qualified", "Role, experience and skill match meet the threshold."

    return "excluded", "Overall match score is below the qualification threshold."


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    print("Loading resume...")

    resume_text = extract_resume_text()
    resume_skills = detect_skills(resume_text)

    print(f"Resume skills detected: {len(resume_skills)}")
    print(", ".join(sorted(resume_skills)))

    print("\nLoading validated job contacts...")

    with open(INPUT_FILE, encoding="utf-8") as file:
        jobs = json.load(file)

    results = []

    for job in jobs:
        job_text = get_job_text(job)

        role_match = classify_role(job)

        experience_match = calculate_experience_match(
            job_text
        )

        skill_match = calculate_skill_match(
            job_text,
            resume_skills,
        )

        overall_score = calculate_overall_score(
            role_match,
            experience_match,
            skill_match,
        )

        review_status, review_reason = determine_review_status(
            role_match,
            experience_match,
            skill_match,
            overall_score,
        )

        result = dict(job)

        result["role_match"] = role_match
        result["experience_match"] = experience_match
        result["skill_match"] = skill_match

        result["overall_match"] = {
            "score": overall_score,
            "qualified": review_status == "qualified",
            "threshold": MATCH_THRESHOLD,
        }

        result["review_status"] = review_status
        result["review_reason"] = review_reason
        result["eligible_emails"] = get_eligible_emails(job)

        results.append(result)

    results.sort(
        key=lambda item: item["overall_match"]["score"],
        reverse=True,
    )

    qualified_jobs = [
        job for job in results
        if job["review_status"] == "qualified"
    ]

    manual_review_jobs = [
        job for job in results
        if job["review_status"] == "manual_review"
    ]

    excluded_jobs = [
        job for job in results
        if job["review_status"] == "excluded"
    ]

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print("\n" + "=" * 75)
    print("JOB MATCHING SUMMARY")
    print("=" * 75)

    print(f"Total jobs processed: {len(results)}")
    print(f"Qualified jobs: {len(qualified_jobs)}")
    print(f"Manual review: {len(manual_review_jobs)}")
    print(f"Excluded jobs: {len(excluded_jobs)}")
    print(f"Overall match threshold: {MATCH_THRESHOLD}%")

    print("\nTOP QUALIFIED JOBS")
    print("-" * 75)

    for index, job in enumerate(qualified_jobs[:20], start=1):
        role = job["role_match"]
        experience = job["experience_match"]
        skills = job["skill_match"]
        overall = job["overall_match"]

        print(f"\n{index}. {role.get('title', 'Untitled')}")
        print(f"   Overall score: {overall['score']}%")
        print(f"   Role: {role['category']}")
        print(f"   Experience: {experience['status']}")
        print(f"   Required years: {experience['required_years']}")
        print(f"   Skill match: {skills['match_percentage']}%")
        print(f"   Matched skills: {', '.join(skills['matched_skills'])}")
        print(f"   Missing skills: {', '.join(skills['missing_skills'])}")
        print(f"   URL: {job.get('original_url', 'N/A')}")

        emails = job["eligible_emails"]

        if emails:
            print(
                "   Eligible contacts: "
                + ", ".join(
                    item.get("email", "")
                    for item in emails
                )
            )
        else:
            print("   Eligible contacts: None")

    print("\n" + "=" * 75)
    print(f"Results saved to: {OUTPUT_FILE}")
    print("=" * 75)


if __name__ == "__main__":
    main()
