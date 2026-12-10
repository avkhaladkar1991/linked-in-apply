import re

VERIFIED_SKILLS = {
    "kubernetes", "gke", "docker", "terraform", "ansible",
    "jenkins", "ci/cd", "aws", "gcp", "helm", "linux",
    "prometheus", "grafana", "python",
    "infrastructure automation", "cloud infrastructure",
    "troubleshooting", "llm", "rag"
}

PLACEHOLDER_PATTERNS = [
    r"\[[^\]]+\]",
    r"\{[^}]+\}",
    r"<[^>]+>",
]

WRONG_PERSPECTIVE_PHRASES = [
    "we noticed your profile",
    "we are interested in your expertise",
    "we believe you may be interested",
    "your profile matches our",
    "we would appreciate the opportunity",
    "we came across your profile",
]


def validate_draft(draft):
    issues = []

    text = draft.get("email_draft", "").strip()
    lower_text = text.lower()

    # Subject validation
    if not re.search(r"(?im)^subject\s*:", text):
        issues.append("Missing subject line")

    # Placeholder validation
    for pattern in PLACEHOLDER_PATTERNS:
        if re.search(pattern, text):
            issues.append("Contains placeholder text")
            break

    # Detect empty recipient greeting
    if re.search(r"(?im)^dear\s*,\s*$", text):
        issues.append("Greeting has no recipient")

    # Perspective validation
    if any(phrase in lower_text for phrase in WRONG_PERSPECTIVE_PHRASES):
        issues.append("Wrong email perspective")

    # Length validation
    word_count = len(text.split())

    if word_count > 120:
        issues.append(f"Too long: {word_count} words")

    # Greeting validation
    if not re.search(r"(?im)^(hello|hi|dear)\b", text):
        issues.append("Missing greeting")

    # Closing validation
    if not re.search(
        r"(?im)^(thank you|thanks|best regards|regards|sincerely)",
        text
    ):
        issues.append("Missing professional closing")

    return {
        "status": "passed" if not issues else "failed",
        "issues": issues,
        "word_count": word_count
    }