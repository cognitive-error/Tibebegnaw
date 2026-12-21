import re

from app.services.hypothesis import detect_research_domains, extract_keywords

from app.services.hypothesis import detect_research_domains, extract_keywords


STOPWORDS = {
    "about", "above", "after", "against", "among", "also", "and", "are",
    "because", "been", "being", "between", "both", "can", "could", "does",
    "during", "each", "from", "have", "having", "into", "increase",
    "increases", "increased", "increasing", "its", "long", "may", "more",
    "most", "not", "over", "risk", "such", "than", "that", "the", "their",
    "them", "there", "these", "this", "through", "those", "with", "within",
    "without", "would", "while", "which", "what", "when", "where",
    "whether", "significantly", "associated", "effects", "effect",
}

CONCEPTS = {
    "exposure": (
        "pm2.5", "pm 2.5", "fine particulate matter", "particulate matter",
        "air pollution", "air pollutant", "pollution exposure",
    ),
    "outcome": (
        "cardiovascular disease", "cardiovascular", "heart disease",
        "coronary heart", "myocardial infarction", "stroke", "mortality",
        "premature death",
    ),
    "risk_factor": (
        "type 2 diabetes", "diabetes", "hypertension", "high blood pressure",
        "metabolic condition", "metabolic disease",
    ),
    "mechanism": (
        "systemic inflammation", "inflammation", "oxidative stress",
        "endothelial dysfunction", "autonomic regulation",
    ),
}

STUDY_TYPE_TERMS = {
    "Systematic review or meta-analysis": (
        "systematic review", "meta-analysis", "meta analysis",
    ),
    "Review": ("literature review", "review article", "narrative review"),
    "Clinical study or trial": (
        "clinical trial", "randomized", "randomised", "patients", "clinical study",
    ),
    "Observational or epidemiological study": (
        "cohort", "case-control", "case control", "cross-sectional",
        "cross sectional", "epidemiological", "population-based",
    ),
    "Experimental or laboratory study": (
        "in vitro", "in vivo", "animal model", "experimental",
        "randomized controlled",
    ),
    "Computational or prediction study": (
        "machine learning", "deep learning", "prediction model",
        "risk prediction", "neural network", "artificial intelligence",
    ),
}


def _tokens(value):
    return {
        token for token in re.findall(r"[a-z0-9]+", str(value or "").lower())
        if len(token) > 2 and token not in STOPWORDS
    }


def _matches(text, terms):
    return [term for term in terms if term in text]


def categorize_paper(paper, idea):
    """Attach transparent, rule-based topic, study-type and relevance labels."""
    text = f'{paper.get("title") or ""} {paper.get("abstract") or ""}'.lower()
    idea_text = str(idea or "").lower()
    matched = {
        group: _matches(text, [term for term in terms if term in idea_text])
        for group, terms in CONCEPTS.items()
    }
    matched_groups = [group for group, terms in matched.items() if terms]
    expected_groups = [
        group for group, terms in CONCEPTS.items()
        if any(term in idea_text for term in terms)
    ]

    idea_tokens = _tokens(idea)
    paper_tokens = _tokens(text)
    overlap = idea_tokens.intersection(paper_tokens)
    lexical_score = min(
        40, round(40 * len(overlap) / max(1, min(len(idea_tokens), 20)))
    )
    concept_score = round(
        60 * len(matched_groups) / max(1, len(expected_groups))
    ) if expected_groups else 0
    score = min(100, concept_score + lexical_score)

    has_exposure = bool(matched["exposure"])
    has_outcome = bool(matched["outcome"])
    has_risk_factor = bool(matched["risk_factor"])

    if has_exposure and has_outcome:
        relevance = "direct"
    elif len(matched_groups) >= 2 and score >= 25:
        relevance = "partial"
    elif not expected_groups and lexical_score >= 25:
        relevance = "partial"
    elif len(matched_groups) == 1 and lexical_score >= 25:
        relevance = "partial"
    else:
        relevance = "weak"

    categories = []
    if has_exposure and has_outcome:
        categories.append("Direct exposure-outcome research")
    if matched["mechanism"]:
        categories.append("Biological mechanisms")
    if has_risk_factor:
        categories.append("Comorbidities and risk factors")
    if has_exposure and has_risk_factor:
        categories.append("Combined or interacting risk factors")
    if not categories:
        categories.append("Background or adjacent research")

    study_type = "Study type not identified from available metadata"
    for label, terms in STUDY_TYPE_TERMS.items():
        if any(term in text for term in terms):
            study_type = label
            break

    domains = detect_research_domains(text)
    categories.extend(f"Domain: {domain}" for domain in domains)
    paper.update({
        "research_categories": categories,
        "research_domains": domains,
        "extracted_keywords": extract_keywords(text, limit=10),
        "study_type": study_type,
        "relevance_level": relevance,
        "relevance_score": score,
        "matched_concepts": matched_groups,
    })
    return paper
