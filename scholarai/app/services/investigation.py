from app.services.gemini import analyze_evidence
from app.services.scholarxiv import search_papers


def _empty_report(idea, retrieval, papers, message):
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
        "references": [
            {
                "title": paper["title"],
                "authors": paper["authors"],
                "year": paper["year"],
                "url": paper["url"],
                "doi": paper["doi"],
            }
            for paper in papers
        ],
        "research_idea": idea,
        "papers_retrieved": len(papers),
        "papers_analyzed": 0,
        "retrieval": retrieval,
        "providers": {"literature": "ScholarXIV", "analysis": "Google Gemini"},
    }


def investigate(idea, config):
    papers, retrieval = search_papers(idea, config, include_metadata=True)

    if not papers:
        return _empty_report(
            idea,
            retrieval,
            papers,
            "ScholarXIV returned no matching papers. This means the search did not retrieve evidence; it does not mean the hypothesis is false.",
        )

    analyzable_papers = [
        paper for paper in papers
        if isinstance(paper.get("abstract"), str) and paper["abstract"].strip()
    ]

    if not analyzable_papers:
        return _empty_report(
            idea,
            retrieval,
            papers,
            "Papers were found, but none contained an abstract that could be assessed. The report cannot classify the hypothesis from titles alone.",
        )

    report = analyze_evidence(idea, analyzable_papers, config)
    report["papers_retrieved"] = len(papers)
    report["papers_analyzed"] = len(analyzable_papers)
    report["research_idea"] = idea
    report["retrieval"] = retrieval

    missing_abstracts = len(papers) - len(analyzable_papers)
    if missing_abstracts:
        report.setdefault("limitations", []).append(
            f"{missing_abstracts} retrieved paper(s) had no abstract and were excluded from AI evidence analysis."
        )
    if retrieval.get("note"):
        report.setdefault("limitations", []).append(str(retrieval["note"]))

    report["providers"] = {
        "literature": "ScholarXIV",
        "analysis": "Google Gemini",
    }
    return report
