import logging
import socket

import requests

from app.services.errors import IntegrationError


logger = logging.getLogger(__name__)


def _network_error(exc, service):
    detail = str(exc).lower()
    if isinstance(exc, requests.exceptions.Timeout):
        return IntegrationError(
            f"{service.upper()}_TIMEOUT",
            f"{service} did not respond in time. Please try again.",
            504,
        )
    if isinstance(exc, requests.exceptions.ConnectionError):
        dns_terms = (
            "name or service not known",
            "getaddrinfo failed",
            "nameresolutionerror",
            "temporary failure in name resolution",
        )
        if any(term in detail for term in dns_terms) or isinstance(
            exc.__cause__, socket.gaierror
        ):
            return IntegrationError(
                f"{service.upper()}_DNS_ERROR",
                f"Could not resolve the {service} server address. Check the server's DNS/network access.",
                502,
            )
        return IntegrationError(
            f"{service.upper()}_CONNECTION_ERROR",
            f"Could not connect to {service}. Check network access and try again.",
            502,
        )
    return IntegrationError(
        f"{service.upper()}_REQUEST_ERROR",
        f"Could not complete the request to {service}.",
        502,
    )


def _normalize_authors(value):
    if isinstance(value, list):
        names = []
        for author in value[:20]:
            if isinstance(author, dict):
                name = author.get("name") or author.get("fullName")
                if name:
                    names.append(str(name))
            elif author:
                names.append(str(author))
        return ", ".join(names)
    if isinstance(value, str):
        return value.strip()
    return ""


def _normalize_paper(paper):
    if not isinstance(paper, dict):
        return None

    title = paper.get("title") or paper.get("name")
    if not isinstance(title, str) or not title.strip():
        logger.warning("Skipping ScholarXIV result without a title")
        return None

    published = paper.get("published") or paper.get("publicationDate") or ""
    year = paper.get("year") or ""
    if not year and isinstance(published, str) and len(published) >= 4:
        year = published[:4]

    sources = paper.get("sources") or paper.get("source") or []
    if isinstance(sources, str):
        sources = [sources]
    if not isinstance(sources, list):
        sources = []

    return {
        "paper_id": paper.get("extractedID") or paper.get("externalID") or paper.get("id") or "",
        "title": title.strip(),
        "abstract": (
            paper.get("summary")
            or paper.get("abstract")
            or paper.get("description")
            or ""
        ),
        "authors": _normalize_authors(paper.get("authors")),
        "year": year,
        "published": published,
        "url": paper.get("url") or paper.get("absLink") or paper.get("id") or "",
        "pdf_url": paper.get("pdfLink") or paper.get("pdfUrl") or "",
        "doi": paper.get("doi") or "",
        "source": paper.get("source") or (sources[0] if sources else "ScholarXIV"),
        "sources": sources,
        "category": paper.get("category") or paper.get("primaryCategory") or "",
        "study_type": paper.get("workType") or paper.get("publicationType") or "",
        "citation_count": paper.get("citationCount"),
    }


def _deduplicate_papers(papers):
    unique = []
    seen = set()

    for paper in papers:
        doi = str(paper.get("doi") or "").strip().lower()
        paper_id = str(paper.get("paper_id") or "").strip().lower()
        normalized_title = " ".join(paper["title"].casefold().split())

        key = (
            f"doi:{doi}" if doi
            else f"id:{paper_id}" if paper_id
            else f"title:{normalized_title}"
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(paper)

    return unique


def search_papers(idea, config, include_metadata=False):
    """
    Search ScholarXIV's federated Papers API.

    The GET q= endpoint searches every source enabled for the API key.
    The old fielded POST ti= endpoint searched only ScholarXIV's arXiv
    database, which is too narrow for medical and clinical hypotheses.

    Set include_metadata=True to also receive source coverage, API notes,
    and pagination details.
    """
    api_key = config.get("SCHOLARXIV_API_KEY")
    if not api_key:
        raise IntegrationError(
            "SCHOLARXIV_NOT_CONFIGURED",
            "ScholarXIV is not configured. Add SCHOLARXIV_API_KEY to your server environment.",
            503,
        )

    query = idea.strip() if isinstance(idea, str) else ""
    if not query:
        raise IntegrationError(
            "SCHOLARXIV_EMPTY_QUERY",
            "Enter a research question or hypothesis before searching.",
            400,
        )

    base_url = config.get(
        "SCHOLARXIV_BASE_URL",
        "https://scholarxiv.com",
    ).rstrip("/")
    url = f"{base_url}/api/v1/papers/search"

    try:
        limit = int(config.get("SCHOLARXIV_MAX_RESULTS", 8))
    except (TypeError, ValueError):
        limit = 8
    limit = max(1, min(limit, 50))

    params = {
        "q": query,
        "page": 0,
        "limit": limit,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }

    logger.info(
        "Starting ScholarXIV federated search (query_length=%s, limit=%s)",
        len(query),
        limit,
    )

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=float(config.get("SCHOLARXIV_TIMEOUT", 25)),
        )
    except requests.exceptions.RequestException as exc:
        logger.exception("ScholarXIV network request failed")
        raise _network_error(exc, "ScholarXIV") from exc

    logger.info("ScholarXIV HTTP status: %s", response.status_code)

    if not response.ok:
        logger.error(
            "ScholarXIV API error: HTTP %s | response: %s",
            response.status_code,
            response.text[:1000],
        )

    if response.status_code in (401, 403):
        raise IntegrationError(
            "SCHOLARXIV_AUTH_ERROR",
            "ScholarXIV rejected the API key. Check that SCHOLARXIV_API_KEY is valid and active.",
            502,
        )
    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        logger.warning("ScholarXIV rate limit reached; Retry-After=%s", retry_after)
        raise IntegrationError(
            "SCHOLARXIV_RATE_LIMIT",
            "ScholarXIV rate limit reached. Wait briefly before trying again.",
            429,
        )
    if response.status_code >= 500:
        raise IntegrationError(
            "SCHOLARXIV_UNAVAILABLE",
            "ScholarXIV is temporarily unavailable. Please try again later.",
            502,
        )
    if not response.ok:
        raise IntegrationError(
            "SCHOLARXIV_REQUEST_FAILED",
            f"ScholarXIV returned HTTP {response.status_code}. Check the API endpoint and request parameters.",
            502,
        )

    try:
        payload = response.json()
    except ValueError as exc:
        logger.exception("ScholarXIV returned invalid JSON")
        raise IntegrationError(
            "SCHOLARXIV_INVALID_RESPONSE",
            "ScholarXIV returned a response that was not valid JSON.",
            502,
        ) from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        logger.error(
            "Unexpected ScholarXIV response shape: type=%s keys=%s",
            type(payload).__name__,
            list(payload.keys()) if isinstance(payload, dict) else [],
        )
        raise IntegrationError(
            "SCHOLARXIV_INVALID_RESPONSE",
            "ScholarXIV returned an unexpected response structure. Check the Papers API response.",
            502,
        )

    raw_papers = payload["data"]
    normalized = [
        paper
        for paper in (_normalize_paper(item) for item in raw_papers)
        if paper is not None
    ]
    papers = _deduplicate_papers(normalized)

    pagination = payload.get("pagination")
    by_source = payload.get("bySource") or {}
    sources = payload.get("sources") or (
        list(by_source.keys()) if isinstance(by_source, dict) else []
    )
    note = payload.get("note") or ""

    logger.info(
        "ScholarXIV returned %s raw papers, %s usable unique papers; sources=%s",
        len(raw_papers),
        len(papers),
        sources,
    )

    metadata = {
        "query": query,
        "sources": sources,
        "by_source": by_source,
        "note": note,
        "pagination": pagination if isinstance(pagination, dict) else {},
        "raw_results": len(raw_papers),
        "unique_results": len(papers),
    }

    return (papers, metadata) if include_metadata else papers
