from pypdf import PdfReader
import re

RESUME_PATH = "resume/Akshay_Khaladkar_Resume.pdf"
MATCH_THRESHOLD = 50
MIN_JOB_SKILLS_FOR_SCORING = 5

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
    "ansible automation platform": ["ansible automation platform", "aap"],
    "python": ["python"],
    "linux": ["linux"],
    "rhel": ["rhel", "red hat enterprise linux"],
    "windows server": ["windows server"],
    "f5": ["f5", "big-ip", "bigip"],
    "ssl": ["ssl", "tls"],
    "vpn": ["vpn"],
    "gcp load balancer": ["gcp load balancer", "google cloud load balancer"],
    "aws cloudwatch": ["cloudwatch"],
    "aws s3": ["s3"],
    "aws iam": ["iam"],
    "infrastructure as code": ["infrastructure as code", "iac"],
    "ci/cd": ["ci/cd", "continuous integration", "continuous delivery"],
    "gitops": ["gitops"],
    "patching": ["patching", "security patch"],
    "system hardening": ["system hardening", "hardening"],
    "vulnerability remediation": ["vulnerability remediation"],
    "rag": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "llm": ["llm", "large language model", "large language models"],
    "ai log analysis": ["ai-assisted log analysis", "log analysis"],
    "prometheus": ["prometheus"],
    "grafana": ["grafana"],
}

def extract_resume_text():
    reader = PdfReader(RESUME_PATH)
    return "\n".join(page.extract_text() or "" for page in reader.pages)

def detect_skills(text):
    text = text.lower()
    found = set()

    for skill, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
            if re.search(pattern, text):
                found.add(skill)
                break

    return found

def calculate_match(job_text, resume_skills):
    job_skills = detect_skills(job_text)

    if not job_skills:
        return {
            "match_percentage": 0,
            "matched_skills": [],
            "missing_skills": [],
            "job_skills": [],
            "qualified": False,
        }

    matched = resume_skills.intersection(job_skills)
    missing = job_skills - resume_skills

    # Prevent short job descriptions from receiving inflated scores
    scoring_denominator = max(
        len(job_skills),
        MIN_JOB_SKILLS_FOR_SCORING
    )

    percentage = round(len(matched) / scoring_denominator * 100)

    return {
        "match_percentage": percentage,
        "matched_skills": sorted(matched),
        "missing_skills": sorted(missing),
        "job_skills": sorted(job_skills),
        "qualified": percentage >= MATCH_THRESHOLD,
    }

def main():
    resume_text = extract_resume_text()
    resume_skills = detect_skills(resume_text)

    print("\nSkills extracted from resume:")
    print(", ".join(sorted(resume_skills)))

    print("\nPaste Job Description. Enter END on a new line to finish:")
    lines = []

    while True:
        line = input()
        if line.strip() == "END":
            break
        lines.append(line)

    result = calculate_match("\n".join(lines), resume_skills)

    print("\n" + "=" * 50)
    print("JOB MATCH RESULT")
    print("=" * 50)
    print(f"Match percentage: {result['match_percentage']}%")
    print(f"Qualified: {'YES' if result['qualified'] else 'NO'}")
    print(f"Matched skills: {', '.join(result['matched_skills'])}")
    print(f"Missing skills: {', '.join(result['missing_skills'])}")
    print("=" * 50)

if __name__ == "__main__":
    main()