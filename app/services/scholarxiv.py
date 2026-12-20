import logging
import math
import socket

import requests

from app.services.errors import IntegrationError


logger = logging.getLogger(__name__)


SEARCH_CONCEPTS = {
    "exposure": (
        "pm2.5", "pm 2.5", "fine particulate matter", "particulate matter",
        "air pollution",
    ),
    "outcome": (
        "cardiovascular disease", "cardiovascular", "heart disease",
        "coronary heart", "stroke", "mortality",
    ),
    "risk_factor": (
        "type 2 diabetes", "diabetes", "hypertension", "high blood pressure",
    ),
    "mechanism": (
        "systemic inflammation", "inflammation", "oxidative stress",
        "endothelial dysfunction",
    ),
}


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
            "name or service not known", "getaddrinfo failed",
            "nameresolutionerror", "temporary failure in name resolution",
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
        "abstract": paper.get("summary") or paper.get("abstract") or paper.get("description") or "",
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
            f"doi:{doi}" if doi else
            f"id:{paper_id}" if paper_id else
            f"title:{normalized_title}"
        )
        if key not in seen:
            seen.add(key)
            unique.append(paper)
    return unique


def build_search_queries(idea):
    """Create a few focused queries without replacing the user's original query."""
    original = " ".join(str(idea or "").split())
    if not original:
        return []

    lower = original.lower()
    matched = {
        group: next((term for term in terms if term in lower), "")
        for group, terms in SEARCH_CONCEPTS.items()
    }
    queries = [original[:500]]

    if matched["exposure"] and matched["outcome"]:
        queries.append(f'{matched["exposure"]} {matched["outcome"]}')
    if matched["exposure"] and matched["risk_factor"] and matched["outcome"]:
        queries.append(
            f'{matched["exposure"]} {matched["risk_factor"]} {matched["outcome"]}'
        )
    if matched["mechanism"] and matched["outcome"]:
        queries.append(f'{matched["mechanism"]} {matched["outcome"]}')

    unique = []
    seen = set()
    for query in queries:
        key = query.casefold()
        if key not in seen:
            seen.add(key)
            unique.append(query)
    return unique[:4]


def _request_search_page(url, headers, query, page, limit, timeout):
    params = {"q": query, "page": page, "limit": limit}
    try:
        response = requests.get(
            url, headers=headers, params=params, timeout=timeout
        )
    except requests.exceptions.RequestException as exc:
        logger.exception("ScholarXIV network request failed")
        raise _network_error(exc, "ScholarXIV") from exc

    if not response.ok:
        logger.error(
            "ScholarXIV API error: HTTP %s | response: %s",
            response.status_code, response.text[:1000],
        )
    if response.status_code in (401, 403):
        raise IntegrationError(
            "SCHOLARXIV_AUTH_ERROR",
            "ScholarXIV rejected the API key. Check that SCHOLARXIV_API_KEY is valid and active.",
            502,
        )
    if response.status_code == 429:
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
        raise IntegrationError(
            "SCHOLARXIV_INVALID_RESPONSE",
            "ScholarXIV returned a response that was not valid JSON.",
            502,
        ) from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise IntegrationError(
            "SCHOLARXIV_INVALID_RESPONSE",
            "ScholarXIV returned an unexpected response structure.",
            502,
        )
    return payload


def search_papers(idea, config, include_metadata=False):
    """Search several focused ScholarXIV queries and follow available pages."""
    api_key = config.get("SCHOLARXIV_API_KEY")
    if not api_key:
        raise IntegrationError(
            "SCHOLARXIV_NOT_CONFIGURED",
            "ScholarXIV is not configured. Add SCHOLARXIV_API_KEY to your server environment.",
            503,
        )

    queries = build_search_queries(idea)
    if not queries:
        raise IntegrationError(
            "SCHOLARXIV_EMPTY_QUERY",
            "Enter a research question or hypothesis before searching.",
            400,
        )

    base_url = config.get("SCHOLARXIV_BASE_URL", "https://scholarxiv.com").rstrip("/")
    url = f"{base_url}/api/v1/papers/search"
    try:
        max_results = max(1, min(int(config.get("SCHOLARXIV_MAX_RESULTS", 50)), 100))
        max_pages = max(1, min(int(config.get("SCHOLARXIV_MAX_PAGES", 2)), 5))
        timeout = float(config.get("SCHOLARXIV_TIMEOUT", 25))
    except (TypeError, ValueError):
        max_results, max_pages, timeout = 50, 2, 25.0

    per_query_limit = min(
        50,
        max(5, int(config.get(
            "SCHOLARXIV_QUERY_RESULTS",
            math.ceil(max_results / len(queries)),
        ))),
    )
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    }

    raw_items = []
    query_pages = []
    notes = []
    sources_seen = []
    by_source = {}

    # Search page zero for every focused query before fetching later pages.
    first_pages = []
    for query in queries:
        payload = _request_search_page(
            url, headers, query, 0, per_query_limit, timeout
        )
        first_pages.append((query, payload))
    page_queue = [(query, payload, 0) for query, payload in first_pages]

    for page_number in range(max_pages):
        current = page_queue if page_number == 0 else []
        if page_number > 0:
            for query, previous_payload in first_pages:
                previous_pagination = previous_payload.get("pagination") or {}
                if previous_pagination.get("hasMore") or previous_pagination.get("has_more"):
                    payload = _request_search_page(
                        url, headers, query, page_number, per_query_limit, timeout
                    )
                    current.append((query, payload, page_number))
        if not current:
            break

        for query, payload, page in current:
            raw_items.extend(payload.get("data", []))
            pagination = payload.get("pagination") or {}
            query_pages.append({
                "query": query,
                "page": page,
                "returned": len(payload.get("data", [])),
                "has_more": bool(
                    pagination.get("hasMore") or pagination.get("has_more")
                ),
            })
            note = payload.get("note")
            if note and str(note) not in notes:
                notes.append(str(note))

            source_values = payload.get("sources") or []
            if isinstance(source_values, str):
                source_values = [source_values]
            for source in source_values:
                if source not in sources_seen:
                    sources_seen.append(source)

            source_counts = payload.get("bySource") or {}
            if isinstance(source_counts, dict):
                for source, details in source_counts.items():
                    by_source[source] = details

        if len(_deduplicate_papers([
            item for item in (_normalize_paper(raw) for raw in raw_items)
            if item is not None
        ])) >= max_results:
            break
        first_pages = [
            (query, payload) for query, payload, page in current
            if page == 0
        ] or first_pages

    normalized = [
        paper for paper in (_normalize_paper(item) for item in raw_items)
        if paper is not None
    ]
    papers = _deduplicate_papers(normalized)[:max_results]

    logger.info(
        "ScholarXIV search complete: queries=%s raw=%s unique=%s",
        len(queries), len(raw_items), len(papers),
    )
    metadata = {
        "query": queries[0],
        "queries": queries,
        "query_pages": query_pages,
        "sources": sources_seen,
        "by_source": by_source,
        "note": " ".join(notes),
        "pagination": {
            "pages_fetched": len(query_pages),
            "max_pages_per_query": max_pages,
            "result_limit": max_results,
            "per_query_limit": per_query_limit,
        },
        "raw_results": len(raw_items),
        "unique_results": len(_deduplicate_papers(normalized)),
    }
    return (papers, metadata) if include_metadata else papers
