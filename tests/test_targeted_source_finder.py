import app.contacts.targeted_source_finder as finder


def test_clean_skills_removes_experience_phrases():
    skills = [
        "AWS",
        "5+ years",
        "3 years of experience",
        "Terraform",
        "AWS",
    ]

    assert finder.clean_skills(skills) == [
        "AWS",
        "Terraform",
    ]


def test_build_query_uses_company_role_and_location():
    details = {
        "company": "Nearform",
        "job_title": "Senior DevOps Engineer",
        "location": "Pune",
        "required_skills": ["AWS", "Terraform"],
    }

    query = finder.build_query(details)

    assert "Nearform" in query
    assert "Senior DevOps Engineer" in query
    assert "Pune" in query
    assert "job careers hiring" in query


def test_build_query_uses_skills_when_company_is_missing():
    details = {
        "company": None,
        "job_title": "DevOps Engineer",
        "location": None,
        "required_skills": ["AWS", "Terraform", "Kubernetes"],
    }

    query = finder.build_query(details)

    assert "AWS" in query
    assert "Terraform" in query
    assert "Kubernetes" in query


def test_relevance_score_rewards_exact_company_and_role():
    details = {
        "company": "Nearform",
        "job_title": "Senior DevOps Engineer",
        "location": "Pune",
        "required_skills": ["AWS", "Terraform"],
    }

    result = {
        "title": "Nearform Senior DevOps Engineer",
        "snippet": "Hiring in Pune. AWS and Terraform experience required.",
        "link": "https://example.com/jobs/123",
    }

    score, matched = finder.relevance_score(result, details)

    assert score > 0
    assert "nearform" in matched
    assert "pune" in matched
    assert {item.lower() for item in matched} >= {"aws", "terraform"}


def test_unrelated_result_has_zero_relevance():
    details = {
        "company": "Nearform",
        "job_title": "Senior DevOps Engineer",
        "location": "Pune",
        "required_skills": ["AWS", "Terraform"],
    }

    result = {
        "title": "Marketing Manager",
        "snippet": "Digital marketing and sales opportunities",
        "link": "https://example.com/marketing",
    }

    score, matched = finder.relevance_score(result, details)

    assert score == 0
    assert matched == []


def test_search_google_uses_cache_without_api_call(monkeypatch):
    cached_results = [
        {
            "title": "Nearform Senior DevOps Engineer",
            "link": "https://example.com/jobs/123",
        }
    ]

    def fail_if_called(*args, **kwargs):
        raise AssertionError("API should not be called for cached query")

    monkeypatch.setattr(finder.client, "search", fail_if_called)

    results, searched = finder.search_google(
        "Nearform Senior DevOps Engineer",
        {"Nearform Senior DevOps Engineer": cached_results},
    )

    assert results == cached_results
    assert searched is False


def test_search_google_calls_api_and_caches_results(monkeypatch):
    expected_results = [
        {
            "title": "Nearform Senior DevOps Engineer",
            "link": "https://example.com/jobs/123",
        }
    ]

    class MockClient:
        def search(self, params):
            assert params["engine"] == "google"
            assert params["gl"] == "in"
            assert params["hl"] == "en"

            return {"organic_results": expected_results}

    monkeypatch.setattr(finder, "client", MockClient())

    cache = {}

    results, searched = finder.search_google(
        "Nearform Senior DevOps Engineer",
        cache,
    )

    assert searched is True
    assert results == expected_results
    assert cache["Nearform Senior DevOps Engineer"] == expected_results


def test_process_job_keeps_candidates_unverified(monkeypatch):
    search_results = [
        {
            "title": "Nearform Senior DevOps Engineer",
            "link": "https://example.com/jobs/123",
            "snippet": "AWS and Terraform required",
        }
    ]

    monkeypatch.setattr(
        finder,
        "search_google",
        lambda query, cache: (search_results, False),
    )

    job = {
        "original_job": {
            "title": "Senior DevOps Engineer at Nearform",
            "link": "https://news.google.com/example",
        },
        "extracted_details": {
            "company": "Nearform",
            "job_title": "Senior DevOps Engineer",
            "location": None,
            "required_skills": ["AWS", "Terraform"],
        },
    }

    result = finder.process_job(job, {})

    assert result["source_status"] == "candidate_search_not_verified"
    assert len(result["candidate_sources"]) == 1
    assert result["candidate_sources"][0]["url"] == (
        "https://example.com/jobs/123"
    )
    assert "relevance_score" in result["candidate_sources"][0]


def test_rejects_generic_job_board_urls():
    urls = [
        "https://in.indeed.com/q-aws-terraform-l-remote-jobs.html",
        "https://www.glassdoor.co.in/Job/aws-devops-jobs-SRCH_KO0,10.htm",
        "https://in.linkedin.com/jobs/senior-aws-engineer-jobs",
        "https://www.naukri.com/terraform-kubernetes-jobs",
        "https://jobs.joindevops.com/jobs/remote",
    ]

    for url in urls:
        assert finder.is_generic_search_page(url), url


def test_accepts_specific_job_posting_url():
    url = "https://example.com/careers/jobs/12345-senior-devops-engineer"

    assert not finder.is_generic_search_page(url)


def test_location_mismatch_reduces_relevance():
    details = {
        "company": "Nearform",
        "job_title": "Senior DevOps Engineer",
        "location": "Pune, India",
        "required_skills": ["AWS", "Terraform"],
    }

    matching = {
        "title": "Nearform Senior DevOps Engineer",
        "snippet": "Hiring in Pune, India. AWS and Terraform required.",
        "link": "https://example.com/jobs/123",
    }

    mismatching = {
        "title": "Nearform Senior DevOps Engineer",
        "snippet": "Position based in Tampa, Florida. AWS and Terraform required.",
        "link": "https://example.com/jobs/456",
    }

    matching_score, _ = finder.relevance_score(matching, details)
    mismatching_score, _ = finder.relevance_score(mismatching, details)

    assert matching_score > mismatching_score


def test_process_job_filters_low_relevance_candidates(monkeypatch):
    search_results = [
        {
            "title": "Marketing Manager",
            "link": "https://example.com/jobs/marketing",
            "snippet": "Marketing and sales position.",
        }
    ]

    monkeypatch.setattr(
        finder,
        "search_google",
        lambda query, cache: (search_results, False),
    )

    job = {
        "original_job": {"title": "Senior DevOps Engineer"},
        "extracted_details": {
            "company": "Nearform",
            "job_title": "Senior DevOps Engineer",
            "location": "Pune, India",
            "required_skills": ["AWS", "Terraform"],
        },
    }

    result = finder.process_job(job, {})

    assert result["candidate_sources"] == []
    assert result["source_status"] == "candidate_search_not_verified"


def test_rejects_unrelated_job_title():
    assert not finder.is_relevant_job_title(
        "Marketing Manager",
        "Senior DevOps Engineer"
    )


def test_accepts_relevant_job_title():
    assert finder.is_relevant_job_title(
        "Senior DevOps Engineer - AWS and Kubernetes",
        "Senior DevOps Engineer"
    )


def test_accepts_cloud_role_with_specialization():
    assert finder.is_relevant_job_title(
        "Senior Cloud Infrastructure Engineer",
        "Senior Cloud Engineer (AWS & Terraform)"
    )


def test_process_job_rejects_unrelated_title_with_matching_keywords(
    monkeypatch
):
    search_results = [
        {
            "title": "Marketing Manager",
            "link": "https://example.com/jobs/123",
            "snippet": (
                "Nearform is hiring. DevOps, AWS and Terraform "
                "experience required."
            ),
        }
    ]

    monkeypatch.setattr(
        finder,
        "search_google",
        lambda query, cache: (search_results, False),
    )

    job = {
        "original_job": {"title": "Senior DevOps Engineer"},
        "extracted_details": {
            "company": "Nearform",
            "job_title": "Senior DevOps Engineer",
            "location": "Pune",
            "required_skills": ["AWS", "Terraform"],
        },
    }

    result = finder.process_job(job, {})

    assert result["candidate_sources"] == []
    assert result["rejected_irrelevant_titles"] == 1
    assert result["source_status"] == "candidate_search_not_verified"
