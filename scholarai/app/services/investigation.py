from app.services.gemini import analyze_evidence
from app.services.scholarxiv import search_papers


def investigate(idea, config):
    papers = search_papers(idea, config)
    report = analyze_evidence(idea, papers, config)
    report["papers_retrieved"] = len(papers)
    report["research_idea"] = idea
    report["providers"] = {"literature": "ScholarXIV", "analysis": "Google Gemini"}
    return report
