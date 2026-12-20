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
    SCHOLARXIV_BASE_URL = "https://www.scholarxiv.com"
    SCHOLARXIV_TIMEOUT = 1
    SCHOLARXIV_MAX_RESULTS = 5
    GEMINI_API_KEY = "test-gemini-key"
    GEMINI_MODEL = "gemini-test-model"
    GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
    GEMINI_TIMEOUT = 1


def test_scholarxiv_uses_documented_papers_api_post():
    response = Mock()
    response.status_code = 200
    response.ok = True
    response.json.return_value = {"data": [{
        "title": "A paper", "abstract": "Abstract text",
        "authors": [{"name": "A. Author"}], "year": 2024,
        "url": "https://example.org/paper", "doi": "10.0000/example"
    }]}
    with patch("app.services.scholarxiv.requests.post", return_value=response) as post:
        papers = search_papers("research hypothesis", TestConfig.__dict__)

    assert len(papers) == 1
    assert papers[0]["title"] == "A paper"
    args, kwargs = post.call_args
    assert args[0] == "https://www.scholarxiv.com/api/v1/papers/search"
    assert kwargs["json"]["searchFilterString"] == {"ti": "research hypothesis"}
    assert kwargs["json"]["maxResults"] == 5
    assert kwargs["headers"]["Authorization"] == "Bearer test-scholar-key"


def test_scholarxiv_dns_error_is_classified():
    with patch(
        "app.services.scholarxiv.requests.post",
        side_effect=requests.exceptions.ConnectionError("NameResolutionError: getaddrinfo failed"),
    ):
        with pytest.raises(IntegrationError) as error:
            search_papers("research hypothesis", TestConfig.__dict__)
    assert error.value.code == "SCHOLARXIV_DNS_ERROR"


def test_investigate_combines_retrieval_and_analysis():
    papers = [{"title": "A paper", "abstract": "An abstract", "authors": "A. Author", "year": 2024, "url": "https://example.org", "doi": "", "source": "ScholarXIV"}]
    report = {"verdict": "Mixed evidence", "summary": "Mixed.", "supporting_evidence": [], "opposing_evidence": [], "mixed_evidence": [], "limitations": [], "references": []}
    with patch("app.services.investigation.search_papers", return_value=papers), patch("app.services.investigation.analyze_evidence", return_value=report):
        result = investigate("Does X affect Y?", TestConfig.__dict__)
    assert result["papers_retrieved"] == 1
    assert result["providers"]["literature"] == "ScholarXIV"


def test_investigate_route_rejects_empty_idea():
    app = create_app(TestConfig)
    response = app.test_client().post("/api/investigate", json={"research_idea": " "})
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_investigate_route_returns_report():
    app = create_app(TestConfig)
    report = {"verdict": "Supported", "summary": "Some support.", "supporting_evidence": [], "opposing_evidence": [], "mixed_evidence": [], "limitations": [], "references": []}
    with patch("app.routes.investigate", return_value=report):
        response = app.test_client().post("/api/investigate", json={"research_idea": "A valid hypothesis"})
    assert response.status_code == 200
    assert response.get_json()["verdict"] == "Supported"
