"""Scope validation for medical and biomedical research investigations.

This is an intentionally conservative input guard, not a medical classifier.
It accepts explicit clinical, public-health, biomedical, and disease-related
research language and rejects unrelated general-science or technology topics.
"""

import re

MEDICAL_TERMS = (
    "medical", "medicine", "health", "healthcare", "clinical", "patient",
    "hospital", "diagnos", "therap", "treatment", "disease", "disorder",
    "syndrome", "symptom", "cancer", "tumor", "tumour", "carcinoma",
    "infection", "infectious", "virus", "viral", "bacterial", "pathogen",
    "vaccine", "vaccination", "immun", "antibiotic", "antimicrobial",
    "cardiovascular", "heart disease", "stroke", "hypertension",
    "blood pressure", "diabetes", "glucose", "metabolic", "obesity",
    "mortality", "morbidity", "pregnancy", "maternal", "neonatal",
    "child health", "mental health", "depression", "anxiety", "sleep",
    "cognitive impairment", "alzheimer", "parkinson", "neurolog",
    "kidney", "renal", "liver", "hepatic", "respiratory", "pulmonary",
    "asthma", "copd", "inflammation", "biomarker", "gene expression",
    "genetic", "genomic", "molecular", "cellular", "protein",
    "pharmac", "drug efficacy", "adverse effect", "dose response",
    "epidemiolog", "public health", "nutrition", "physical activity",
    "exercise", "tobacco", "smoking", "substance use", "rehabilitation",
    "pathophysiology", "microbiome", "clinical trial", "randomized",
    "randomised", "cohort study", "case-control", "systematic review",
    "meta-analysis", "medical imaging", "radiology", "pathology",
)

def is_medical_research_question(value):
    """Return True only when the input contains an explicit medical signal."""
    text = re.sub(r"\\s+", " ", str(value or "").casefold()).strip()
    if not text:
        return False
    return any(term in text for term in MEDICAL_TERMS)
