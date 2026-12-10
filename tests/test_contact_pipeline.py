from app.contacts.email_extractor import (
    extract_emails_from_text,
    extract_emails_from_results,
    is_valid_email,
)
from app.contacts.email_contact_matcher import (
    build_candidates,
    classify_email,
)
from app.contacts.candidate_source_validator import (
    canonicalize_url,
    company_match_score,
    deduplicate_candidates,
    evaluate_candidate,
)
from app.contacts.add_recruiter_details import (
    extract_candidates,
    extract_person_name,
    match_search_record,
)


# ---------------------------------------------------------
# Email extractor tests
# ---------------------------------------------------------

def test_extracts_valid_email_addresses():
    text = "Contact jane@example.com or HR@company.org"

    assert extract_emails_from_text(text) == [
        "jane@example.com",
        "hr@company.org",
    ]


def test_rejects_malformed_email_addresses():
    assert is_valid_email("invalid-email") is False
    assert is_valid_email("user@") is False
    assert is_valid_email("user..name@example.com") is False
    assert is_valid_email("user@example..com") is False


def test_email_extraction_preserves_all_sources():
    job = {
        "recruiter_search_results": [
            {
                "query": "recruiter search",
                "search_results": [
                    {
                        "title": "Recruiter contact",
                        "link": "https://example.com/one",
                        "snippet": "Email jane@example.com",
                    },
                    {
                        "title": "Another recruiter result",
                        "link": "https://example.com/two",
                        "snippet": "Contact JANE@example.com",
                    },
                ],
            }
        ]
    }

    result = extract_emails_from_results(job)

    assert len(result) == 1
    assert result[0]["email"] == "jane@example.com"
    assert len(result[0]["sources"]) == 2
    assert result[0]["verification_status"] == "unverified"


def test_empty_email_search_results():
    assert extract_emails_from_results({}) == []


# ---------------------------------------------------------
# Email contact matcher tests
# ---------------------------------------------------------

def test_email_classification():
    assert classify_email("jane@example.com") == "individual_or_other"
    assert classify_email("careers@example.com") == "recruitment"
    assert classify_email("hr@example.com") == "recruitment"
    assert classify_email("info@example.com") == "generic"
    assert classify_email("invalid-email") == "invalid"


def test_email_candidates_are_ranked_and_deduplicated():
    records = [
        {"email": "info@example.com"},
        {"email": "careers@example.com"},
        {"email": "jane@example.com"},
        {"email": "JANE@example.com"},
        {"email": "bad-email"},
    ]

    result = build_candidates(records)

    assert [item["email"] for item in result] == [
        "jane@example.com",
        "careers@example.com",
        "info@example.com",
    ]

    assert all(
        item["verification_status"] == "unverified"
        for item in result
    )


def test_new_email_source_format_is_preserved():
    records = [
        {
            "email": "jane@example.com",
            "sources": [
                {"source_title": "Recruiter profile"},
                {"source_title": "Company page"},
            ],
        }
    ]

    result = build_candidates(records)

    assert len(result[0]["sources"]) == 2
    assert result[0]["source_title"] == "Recruiter profile"


def test_legacy_email_source_format_remains_supported():
    records = [
        {
            "email": "jane@example.com",
            "source_title": "Old recruiter result",
            "source_link": "https://example.com",
        }
    ]

    result = build_candidates(records)

    assert result[0]["sources"][0]["source_title"] == (
        "Old recruiter result"
    )


# ---------------------------------------------------------
# Candidate source validator tests
# ---------------------------------------------------------

def test_url_canonicalization_removes_tracking_parameters():
    first = (
        "https://www.example.com/jobs/123"
        "?utm_source=google&ref=abc"
    )
    second = "https://example.com/jobs/123"

    assert canonicalize_url(first) == canonicalize_url(second)


def test_candidate_urls_are_deduplicated():
    candidates = [
        {"url": "https://www.example.com/job/1?utm_source=google"},
        {"url": "https://example.com/job/1"},
        {"url": "https://example.com/job/2"},
    ]

    result = deduplicate_candidates(candidates)

    assert len(result) == 2


def test_short_company_name_does_not_match_arbitrary_token():
    score, evidence = company_match_score(
        "ABC",
        "ABC DevOps Engineer",
    )

    assert score == 40
    assert evidence == "Exact company match"

    score, evidence = company_match_score(
        "ABC",
        "ABCDEF DevOps Engineer",
    )

    assert score == 0
    assert evidence is None


def test_unrelated_domain_does_not_receive_domain_bonus():
    candidate = {
        "title": "Unrelated article",
        "snippet": "General technology news",
        "url": "https://unrelated-example.com/article",
    }

    result = evaluate_candidate(candidate, {
        "company": "CloudNova",
        "job_title": "Senior DevOps Engineer",
        "location": "Pune",
    })

    assert result["validation_score"] == 0
    assert result["verification_status"] == "not_verified"


def test_search_page_receives_only_one_penalty():
    candidate = {
        "title": "Senior DevOps Engineer",
        "snippet": "CloudNova hiring Senior DevOps Engineer",
        "url": "https://example.com/jobs",
    }

    result = evaluate_candidate(candidate, {
        "company": "CloudNova",
        "job_title": "Senior DevOps Engineer",
        "location": "",
    })

    assert result["validation_score"] == 50
    assert result["evidence"].count(
        "Generic search/listing page penalty"
    ) == 1


# ---------------------------------------------------------
# Recruiter enrichment tests
# ---------------------------------------------------------

def test_extract_person_name_from_recruiter_title():
    assert extract_person_name(
        "Jane Doe - Technical Recruiter | LinkedIn"
    ) == "Jane Doe"


def test_rejects_generic_job_post_title_as_person_name():
    assert extract_person_name(
        "Hiring DevOps Engineers - Recruiter"
    ) is None

    assert extract_person_name(
        "Recruitment Team - Talent Acquisition"
    ) is None


def test_extracts_only_linkedin_personal_profiles():
    groups = [
        {
            "query": "CloudNova recruiter",
            "search_results": [
                {
                    "title": "Jane Doe - Technical Recruiter | LinkedIn",
                    "snippet": "Talent acquisition professional",
                    "link": "https://www.linkedin.com/in/jane-doe",
                },
                {
                    "title": "Hiring DevOps Engineers - Recruiter",
                    "snippet": "Talent acquisition",
                    "link": "https://linkedin.com/company/example",
                },
                {
                    "title": "John Smith - Talent Acquisition | LinkedIn",
                    "snippet": "Recruiting professional",
                    "link": "https://linkedin.com/in/john-smith",
                },
            ],
        }
    ]

    result = extract_candidates(groups)

    assert len(result) == 2
    assert {item["name"] for item in result} == {
        "Jane Doe",
        "John Smith",
    }

    assert all(
        item["verification_status"] == "unverified"
        for item in result
    )


def test_recruiter_profiles_are_deduplicated():
    groups = [
        {
            "query": "recruiter search",
            "search_results": [
                {
                    "title": "Jane Doe - Technical Recruiter",
                    "snippet": "Recruiter",
                    "link": "https://linkedin.com/in/jane-doe",
                },
                {
                    "title": "Jane Doe - Technical Recruiter",
                    "snippet": "Recruiter",
                    "link": "https://www.linkedin.com/in/jane-doe/",
                },
            ],
        }
    ]

    result = extract_candidates(groups)

    assert len(result) == 1


def test_job_matching_prefers_exact_job_link():
    job = {
        "job_title": "Senior DevOps Engineer",
        "job_link": "https://example.com/job/123",
    }

    search_data = [
        {
            "job_title": "Senior DevOps Engineer",
            "job_link": "https://example.com/job/999",
        },
        {
            "job_title": "Different title",
            "job_link": "https://example.com/job/123",
        },
    ]

    result = match_search_record(job, search_data)

    assert result["job_link"] == "https://example.com/job/123"


def test_ambiguous_job_title_match_is_rejected():
    job = {
        "job_title": "Senior DevOps Engineer",
        "job_link": "",
    }

    search_data = [
        {"job_title": "Senior DevOps Engineer"},
        {"job_title": "Senior DevOps Engineer"},
    ]

    assert match_search_record(job, search_data) is None
