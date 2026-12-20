import socket

import requests

from app.services.errors import IntegrationError


def _network_error(exc, service):
    detail = str(exc).lower()
    if isinstance(exc, requests.exceptions.Timeout):
        return IntegrationError(f"{service.upper()}_TIMEOUT", f"{service} did not respond in time. Please try again.", 504)
    if isinstance(exc, requests.exceptions.ConnectionError):
        if any(term in detail for term in ("name or service not known", "getaddrinfo failed", "nameresolutionerror", "temporary failure in name resolution")) or isinstance(exc.__cause__, socket.gaierror):
            return IntegrationError(f"{service.upper()}_DNS_ERROR", f"Could not resolve the {service} server address. Check the server's DNS/network access and verify the configured API hostname.", 502)
        return IntegrationError(f"{service.upper()}_CONNECTION_ERROR", f"Could not connect to {service}. Check network access and try again.", 502)
    return IntegrationError(f"{service.upper()}_REQUEST_ERROR", f"Could not complete the request to {service}.", 502)


def search_papers(idea, config):
    api_key = config.get("SCHOLARXIV_API_KEY")
    if not api_key:
        raise IntegrationError("SCHOLARXIV_NOT_CONFIGURED", "ScholarXIV is not configured. Add SCHOLARXIV_API_KEY to your server environment.", 503)

    base_url = config.get("SCHOLARXIV_BASE_URL", "https://www.scholarxiv.com").rstrip("/")
    url = f"{base_url}/api/v1/papers/search"
    body = {
        "searchFilterString": {"ti": idea},
        "maxResults": int(config.get("SCHOLARXIV_MAX_RESULTS", 8)),
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}

    try:
        response = requests.post(
            url, headers=headers, json=body,
            timeout=float(config.get("SCHOLARXIV_TIMEOUT", 25)),
        )
    except requests.exceptions.RequestException as exc:
        raise _network_error(exc, "ScholarXIV") from exc

    if response.status_code in (401, 403):
        raise IntegrationError("SCHOLARXIV_AUTH_ERROR", "ScholarXIV rejected the API key. Check that SCHOLARXIV_API_KEY is valid and active.", 502)
    if response.status_code == 429:
        raise IntegrationError("SCHOLARXIV_RATE_LIMIT", "ScholarXIV rate limit reached. Wait briefly before trying again.", 429)
    if response.status_code >= 500:
        raise IntegrationError("SCHOLARXIV_UNAVAILABLE", "ScholarXIV is temporarily unavailable. Please try again later.", 502)
    if not response.ok:
        raise IntegrationError("SCHOLARXIV_REQUEST_FAILED", f"ScholarXIV returned HTTP {response.status_code}. Check the API endpoint and request parameters.", 502)

    try:
        payload = response.json()
    except ValueError as exc:
        raise IntegrationError("SCHOLARXIV_INVALID_RESPONSE", "ScholarXIV returned a response that was not valid JSON.", 502) from exc

    raw_papers = payload.get("data", []) if isinstance(payload, dict) else []
    if isinstance(raw_papers, dict):
        raw_papers = raw_papers.get("papers", raw_papers.get("results", []))
    if not isinstance(raw_papers, list):
        raw_papers = []

    papers = []
    for paper in raw_papers:
        if not isinstance(paper, dict):
            continue
        authors = paper.get("authors", [])
        if isinstance(authors, list):
            authors = ", ".join(
                str(author.get("name", author)) if isinstance(author, dict) else str(author)
                for author in authors[:8]
            )
        papers.append({
            "title": paper.get("title") or "Untitled paper",
            "abstract": paper.get("abstract") or paper.get("summary") or "",
            "authors": authors or "",
            "year": paper.get("year") or paper.get("published") or paper.get("publicationDate") or "",
            "url": paper.get("url") or paper.get("paperUrl") or paper.get("pdfUrl") or "",
            "doi": paper.get("doi") or "",
            "source": "ScholarXIV",
        })
    return papers
