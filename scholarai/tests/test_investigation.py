from unittest.mock import Mock, patch

import pytest
import requests

from app import create_app
from app.services.errors import IntegrationError
from app.services.investigation import investigate
from app.services.scholarxiv import search_papers


class TestConfig:
    TESTING = True
    SECRET_KEY = "test"
    SCHOLARXIV_API_KEY = "test-scholar-key"
    SCHOLARXIV_BASE_URL = "https://scholarxiv.com"
    SCHOLARXIV_TIMEOUT = 1
    SCHOLARXIV_MAX_RESULTS = 5
    GEMINI_API_KEY = "test-gemini-key"
    GEMINI_MODEL = "gemini-test-model"
    GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
    GEMINI_TIMEOUT = 1


def _scholarxiv_response(papers=None, note="", sources=None):
    response = Mock()
    response.status_code = 200
    response.ok = True
    response.headers = {}
    response.json.return_value = {
        "data": papers or [],
        "sources": sources or ["arxiv", "pubmed", "europepmc"],
        "bySource": {
            "arxiv": {"count": len(papers or []), "hasMore": False},
            "pubmed": {"count": 0, "hasMore": False},
            "europepmc": {"count": 0, "hasMore": False},
        },
        "note": note,
        "pagination": {"page": 0, "limit": 5, "hasMore": False, "nextPage": None},
    }
    return response


def test_scholarxiv_uses_federated_search_and_normalizes_documented_fields():
    response = _scholarxiv_response(
        papers=[{
            "id": "https://arxiv.org/abs/2401.01234",
            "extractedID": "2401.01234v1",
            "title": "A research paper",
            "summary": "The paper abstract.",
            "authors": ["A. Author", "B. Researcher"],
            "published": "2024-01-10T00:00:00Z",
            "pdfLink": "https://arxiv.org/pdf/2401.01234",
            "doi": "10.0000/example",
            "source": "arxiv",
        }]
    )

    with patch("app.services.scholarxiv.requests.get", return_value=response) as get:
        papers, metadata = search_papers(
            "A long research hypothesis", TestConfig.__dict__, include_metadata=True
        )

    assert len(papers) == 1
    assert papers[0]["title"] == "A research paper"
    assert papers[0]["abstract"] == "The paper abstract."
    assert papers[0]["authors"] == "A. Author, B. Researcher"
    assert papers[0]["year"] == "2024"
    assert papers[0]["pdf_url"] == "https://arxiv.org/pdf/2401.01234"
    assert metadata["sources"] == ["arxiv", "pubmed", "europepmc"]

    args, kwargs = get.call_args
    assert args[0] == "https://scholarxiv.com/api/v1/papers/search"
    assert kwargs["params"] == {
        "q": "A long research hypothesis",
        "page": 0,
        "limit": 5,
    }
    assert kwargs["headers"]["Authorization"] == "Bearer test-scholar-key"


def test_scholarxiv_deduplicates_by_doi():
    response = _scholarxiv_response(papers=[
        {"title": "Paper one", "summary": "Abstract", "doi": "10.1234/ABC"},
        {"title": "Different title for same DOI", "summary": "Abstract", "doi": "10.1234/abc"},
    ])
    with patch("app.services.scholarxiv.requests.get", return_value=response):
        papers = search_papers("research query", TestConfig.__dict__)
    assert len(papers) == 1


def test_scholarxiv_exposes_plan_note_when_external_sources_are_unavailable():
    response = _scholarxiv_response(
        papers=[],
        note="External indexes require a Go plan or above.",
        sources=["arxiv"],
    )
    with patch("app.services.scholarxiv.requests.get", return_value=response):
        papers, metadata = search_papers(
            "medical hypothesis", TestConfig.__dict__, include_metadata=True
        )
    assert papers == []
    assert "Go plan" in metadata["note"]


def test_scholarxiv_dns_error_is_classified():
    with patch(
        "app.services.scholarxiv.requests.get",
        side_effect=requests.exceptions.ConnectionError(
            "NameResolutionError: getaddrinfo failed"
        ),
    ):
        with pytest.raises(IntegrationError) as error:
            search_papers("research hypothesis", TestConfig.__dict__)
    assert error.value.code == "SCHOLARXIV_DNS_ERROR"


def test_investigate_skips_gemini_when_no_papers_are_retrieved():
    metadata = {
        "query": "Does X affect Y?",
        "sources": ["arxiv"],
        "by_source": {"arxiv": {"count": 0, "hasMore": False}},
        "note": "External sources require a paid plan.",
        "pagination": {},
        "raw_results": 0,
        "unique_results": 0,
    }
    with patch(
        "app.services.investigation.search_papers",
        return_value=([], metadata),
    ), patch("app.services.investigation.analyze_evidence") as analyze:
        report = investigate("Does X affect Y?", TestConfig.__dict__)

    analyze.assert_not_called()
    assert report["verdict"] == "Insufficient evidence"
    assert report["papers_retrieved"] == 0
    assert "does not mean the hypothesis is false" in report["summary"]
    assert "paid plan" in " ".join(report["limitations"])


def test_investigate_combines_retrieval_and_analysis():
    papers = [{
        "title": "A paper",
        "abstract": "An abstract",
        "authors": "A. Author",
        "year": 2024,
        "url": "https://example.org",
        "doi": "",
        "source": "pubmed",
    }]
    metadata = {
        "query": "Does X affect Y?",
        "sources": ["pubmed"],
        "by_source": {"pubmed": {"count": 1, "hasMore": False}},
        "note": "",
        "pagination": {},
        "raw_results": 1,
        "unique_results": 1,
    }
    report = {
        "verdict": "Mixed evidence",
        "summary": "Mixed.",
        "supporting_evidence": [],
        "opposing_evidence": [],
        "mixed_evidence": [],
        "limitations": [],
        "references": [],
    }
    with patch(
        "app.services.investigation.search_papers",
        return_value=(papers, metadata),
    ), patch(
        "app.services.investigation.analyze_evidence",
        return_value=report,
    ):
        result = investigate("Does X affect Y?", TestConfig.__dict__)

    assert result["papers_retrieved"] == 1
    assert result["papers_analyzed"] == 1
    assert result["retrieval"]["sources"] == ["pubmed"]
    assert result["providers"]["literature"] == "ScholarXIV"


def test_investigate_route_rejects_empty_idea():
    app = create_app(TestConfig)
    response = app.test_client().post("/api/investigate", json={"research_idea": " "})
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_investigate_route_returns_report():
    app = create_app(TestConfig)
    report = {
        "verdict": "Supported",
        "summary": "Some support.",
        "supporting_evidence": [],
        "opposing_evidence": [],
        "mixed_evidence": [],
        "limitations": [],
        "references": [],
    }
    with patch("app.routes.investigate", return_value=report):
        response = app.test_client().post(
            "/api/investigate",
            json={"research_idea": "A valid hypothesis"},
        )
    assert response.status_code == 200
    assert response.get_json()["verdict"] == "Supported"
