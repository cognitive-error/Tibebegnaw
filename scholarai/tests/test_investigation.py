from unittest.mock import patch

import pytest

from app import create_app
from app.services.errors import IntegrationError
from app.services.investigation import investigate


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
