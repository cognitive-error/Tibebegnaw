from app.services.errors import IntegrationError
from app.services.gemini import analyze_evidence
from app.services.knowledge_graph import analyze_knowledge_graph, assemble_knowledge_graph
from app.services.research import categorize_paper
from app.services.medical_search import score_medical_relevance
from app.services.scholarxiv import search_papers
import time
import uuid

from app.services.storage import save_investigation


def _paper_reference(paper, analyzed=True):
    return {
        "title": paper.get("title", ""),
        "authors": paper.get("authors", ""),
        "year": str(paper.get("year") or ""),
        "url": paper.get("url", ""),
        "doi": paper.get("doi", ""),
        "source": paper.get("source", ""),
        "research_categories": paper.get("research_categories", []),
        "study_type": paper.get("study_type", ""),
        "relevance_level": paper.get("relevance_level", ""),
        "relevance_score": paper.get("relevance_score", 0),
        "medical_relevance_score": paper.get("medical_relevance_score"),
        "medical_relevance_level": paper.get("medical_relevance_level", ""),
        "medical_relevance_components": paper.get("medical_relevance_components", {}),
        "used_in_analysis": analyzed,
    }


def _screening_summary(papers):
    counts = {"direct": 0, "partial": 0, "weak": 0}
    for paper in papers:
        level = paper.get("relevance_level", "weak")
        counts[level] = counts.get(level, 0) + 1
    return counts


def _empty_report(idea, retrieval, papers, message, investigation_id=None):
    limitations = [message]
    if retrieval.get("note"):
        limitations.append(str(retrieval["note"]))
    return {
        "verdict": "Insufficient evidence",
        "summary": message,
        "supporting_evidence": [],
        "opposing_evidence": [],
        "mixed_evidence": [],
        "limitations": limitations,
        "references": [],
        "paper_assessments": [
            _paper_reference(paper, analyzed=False) for paper in papers
        ],
        "research_idea": idea,
        "papers_retrieved": len(papers),
        "papers_selected": 0,
        "papers_analyzed": 0,
        "screening": _screening_summary(papers),
        "retrieval": retrieval,
        "providers": {"literature": "ScholarXIV", "analysis": "Google Gemini"},
        "knowledge_graph": assemble_knowledge_graph(idea, papers, {}),
        "investigation_id": investigation_id,
    }


def investigate(idea, config):
    investigation_started = time.perf_counter()
    investigation_id = str(uuid.uuid4())
    papers, retrieval = search_papers(idea, config, include_metadata=True)

    if not papers:
        retrieval["investigation_duration_seconds"] = round(
            time.perf_counter() - investigation_started, 3
        )
        report = _empty_report(
            idea,
            retrieval,
            papers,
            "ScholarXIV returned no matching papers. This means the search did not retrieve evidence; it does not mean the hypothesis is false.",
            investigation_id,
        )
        save_investigation(config.get("DATABASE_PATH", ""), investigation_id, idea, report)
        return report

    pico = retrieval.get("pico") or {}
    for paper in papers:
        categorize_paper(paper, idea)
        if pico:
            weights = {
                "population": config.get("MEDICAL_SEARCH_WEIGHT_POPULATION", 0.20),
                "exposure": config.get("MEDICAL_SEARCH_WEIGHT_EXPOSURE", 0.25),
                "outcome": config.get("MEDICAL_SEARCH_WEIGHT_OUTCOME", 0.25),
                "study_design": config.get("MEDICAL_SEARCH_WEIGHT_STUDY_DESIGN", 0.15),
                "recency": config.get("MEDICAL_SEARCH_WEIGHT_RECENCY", 0.10),
                "comparator": config.get("MEDICAL_SEARCH_WEIGHT_COMPARATOR", 0.05),
            }
            medical_score = score_medical_relevance(paper, pico, weights=weights)
            paper["medical_relevance_score"] = medical_score["score"]
            paper["medical_relevance_components"] = medical_score["components"]
            paper["medical_relevance_level"] = (
                "strong" if medical_score["score"] >= 70
                else "partial" if medical_score["score"] >= 35
                else "weak"
            )

    analyzable = [
        paper for paper in papers
        if isinstance(paper.get("abstract"), str) and paper["abstract"].strip()
    ]
    try:
        medical_threshold = float(config.get("MEDICAL_SEARCH_RELEVANCE_THRESHOLD", 35))
    except (TypeError, ValueError):
        medical_threshold = 35.0
    selected = [
        paper for paper in analyzable
        if paper.get("relevance_level") in {"direct", "partial"}
        or (pico and paper.get("medical_relevance_score", 0) >= medical_threshold)
    ]
    if pico:
        selected.sort(
            key=lambda paper: (
                paper.get("medical_relevance_score", 0),
                paper.get("relevance_level") == "direct",
                paper.get("relevance_score", 0),
            ),
            reverse=True,
        )
    else:
        selected.sort(
            key=lambda paper: (
                paper.get("relevance_level") == "direct",
                paper.get("relevance_score", 0),
            ),
            reverse=True,
        )

    if not selected:
        retrieval["investigation_duration_seconds"] = round(
            time.perf_counter() - investigation_started, 3
        )
        report = _empty_report(
            idea,
            retrieval,
            papers,
            "Papers were retrieved, but none had enough topical overlap with the hypothesis and a usable abstract to justify evidence analysis. The hypothesis remains unassessed.",
            investigation_id,
        )
        save_investigation(config.get("DATABASE_PATH", ""), investigation_id, idea, report)
        return report

    # Enforce a hard ceiling even if a stale deployment environment variable
    # still requests the old, much larger paper count.
    try:
        max_analysis = max(
            1, min(int(config.get("GEMINI_MAX_ANALYSIS_PAPERS", 8)), 8)
        )
    except (TypeError, ValueError):
        max_analysis = 8
    selected = selected[:max_analysis]

    analysis_error = None
    try:
        report = analyze_evidence(idea, selected, config)
    except IntegrationError as exc:
        # Keep the literature search useful when Gemini is temporarily slow or
        # unavailable. Configuration/authentication errors remain explicit.
        if exc.code in {
            "GEMINI_NOT_CONFIGURED",
            "GEMINI_AUTH_ERROR",
            "GEMINI_MODEL_NOT_FOUND",
            "GEMINI_BAD_REQUEST",
        }:
            raise
        analysis_error = exc
        report = {
            "verdict": "Insufficient evidence",
            "summary": (
                "Relevant papers were retrieved, but Gemini could not complete "
                "the evidence analysis. No scientific conclusion was generated; "
                "review the listed papers and try the analysis again."
            ),
            "supporting_evidence": [],
            "opposing_evidence": [],
            "mixed_evidence": [],
            "limitations": [
                f"Gemini evidence analysis unavailable ({exc.code}): {exc.message}",
                "The retrieved papers are shown without an AI-generated evidence assessment.",
            ],
            "paper_assessments": [],
        }

    report["papers_retrieved"] = len(papers)
    report["papers_selected"] = len(selected)
    report["papers_analyzed"] = 0 if analysis_error else len(selected)
    report["research_idea"] = idea
    report["retrieval"] = retrieval
    report["screening"] = _screening_summary(papers)

    # Avoid making another expensive Gemini request after evidence analysis
    # has already timed out. Preserve a valid empty graph and the paper results.
    if analysis_error:
        report["knowledge_graph"] = assemble_knowledge_graph(idea, selected, {})
        report["knowledge_graph"]["status"] = "unavailable"
        report["knowledge_graph"]["notice"] += (
            " Graph extraction was skipped because Gemini evidence analysis did not complete."
        )
    else:
        # Graph failure must not invalidate an otherwise successful evidence investigation.
        try:
            report["knowledge_graph"] = analyze_knowledge_graph(idea, selected, config)
            report["knowledge_graph"].setdefault("status", "ready")
        except IntegrationError as exc:
            logger_message = f"Knowledge graph unavailable ({exc.code}): {exc.message}"
            report["knowledge_graph"] = assemble_knowledge_graph(idea, selected, {})
            report["knowledge_graph"]["status"] = "unavailable"
            report.setdefault("limitations", []).append(logger_message)

    # Every paper sent to Gemini is listed, even if Gemini only cites a subset
    # in its supporting/opposing/mixed evidence sections.
    assessment_map = {
        " ".join(str(item.get("title") or "").casefold().split()): item
        for item in report.get("paper_assessments", [])
        if isinstance(item, dict)
    }
    assessments = []
    for paper in selected:
        item = _paper_reference(paper, analyzed=analysis_error is None)
        ai_assessment = assessment_map.get(
            " ".join(paper.get("title", "").casefold().split()), {}
        )
        item["quality_notes"] = ai_assessment.get(
            "quality_notes",
            "Study quality cannot be fully assessed from the available metadata and abstract alone.",
        )
        item["study_design"] = ai_assessment.get(
            "study_design", "Not clearly reported in the available abstract."
        )
        assessments.append(item)
    report["paper_assessments"] = assessments
    report["references"] = [_paper_reference(paper) for paper in selected]

    excluded = len(papers) - len(selected)
    if excluded:
        report.setdefault("limitations", []).append(
            f"{excluded} retrieved paper(s) were not included in Gemini analysis because they were weakly relevant, lacked an abstract, or exceeded the analysis limit."
        )
    if retrieval.get("note"):
        report.setdefault("limitations", []).append(str(retrieval["note"]))
    report["providers"] = {
        "literature": "ScholarXIV",
        "analysis": "Google Gemini",
    }
    retrieval["investigation_duration_seconds"] = round(
        time.perf_counter() - investigation_started, 3
    )
    report["investigation_id"] = investigation_id
    report.setdefault("provider_status", {
        "literature": "ScholarXIV",
        "analysis": "Google Gemini",
    })
    save_investigation(
        config.get("DATABASE_PATH", ""),
        investigation_id,
        idea,
        report,
    )
    return report
