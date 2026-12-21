import re

STOPWORDS = {
    "about", "above", "after", "against", "among", "also", "and", "are",
    "because", "been", "being", "between", "both", "can", "could", "does",
    "during", "each", "from", "have", "having", "into", "its", "long",
    "may", "more", "most", "not", "over", "risk", "such", "than", "that",
    "the", "their", "them", "there", "these", "this", "through", "those",
    "with", "within", "without", "would", "while", "which", "what", "when",
    "where", "whether", "significantly", "associated", "effects", "effect",
    "increase", "increases", "increased", "increasing", "decrease", "higher",
    "lower", "compared", "using", "based", "study", "studies", "investigate",
    "investigates", "investigated", "impact", "impacts", "relationship",
    "role", "potential", "versus", "among", "via", "from", "into",
}

TOKEN = re.compile(r"[a-zA-Z][a-zA-Z0-9.+-]*|\d+(?:\.\d+)?")
CLAUSE_SPLIT = re.compile(
    r"\b(?:and|while|whereas|through|via|among|compared with|versus|vs)\b|[,;:]",
    re.IGNORECASE,
)

SYNONYMS = {
    "pm2.5": ("fine particulate matter", "PM 2.5"),
    "fine particulate matter": ("PM2.5", "particulate air pollution"),
    "air pollution": ("ambient air pollution", "air pollutants"),
    "cardiovascular disease": ("heart disease", "cardiovascular events"),
    "type 2 diabetes": ("T2D", "type II diabetes"),
    "antimicrobial resistance": ("antibiotic resistance", "drug-resistant bacteria"),
    "crop disease": ("plant disease", "crop pathogens"),
    "satellite imagery": ("remote sensing", "satellite image data"),
    "soil moisture": ("soil water content", "soil water availability"),
    "machine learning": ("ML algorithms", "computational learning methods"),
}


def extract_keywords(hypothesis, limit=12):
    """Extract salient scientific terms and phrases without external dependencies."""
    text = " ".join(str(hypothesis or "").split())
    if not text:
        return []

    candidates = []
    # Keep meaningful adjacent word pairs/triples, including scientific tokens such as PM2.5.
    tokens = [token.lower() for token in TOKEN.findall(text)]
    for size in (3, 2, 1):
        for start in range(max(0, len(tokens) - size + 1)):
            words = tokens[start:start + size]
            if len(words) != size or all(word in STOPWORDS or len(word) < 3 for word in words):
                continue
            if size > 1 and sum(word in STOPWORDS for word in words) > 1:
                continue
            phrase = " ".join(words)
            if phrase not in candidates:
                candidates.append(phrase)

    # Score phrases by specificity; prefer multi-word scientific concepts.
    scored = []
    for phrase in candidates:
        words = phrase.split()
        score = len(words) * 3 + sum(any(char.isdigit() for char in word) for word in words)
        score += sum(len(word) >= 8 for word in words)
        scored.append((score, len(words), phrase))

    scored.sort(key=lambda item: (item[0], item[1], len(item[2])), reverse=True)
    selected = []
    for _, _, phrase in scored:
        if any(phrase in existing or existing in phrase for existing in selected):
            continue
        selected.append(phrase)
        if len(selected) >= max(1, min(int(limit), 20)):
            break
    return selected


def extract_concept_groups(hypothesis):
    """Create broad, readable concept fragments from hypothesis clauses."""
    clauses = [part.strip(" .") for part in CLAUSE_SPLIT.split(str(hypothesis or "")) if part.strip(" .")]
    groups = []
    for clause in clauses:
        words = [
            word.lower() for word in TOKEN.findall(clause)
            if word.lower() not in STOPWORDS and (len(word) > 2 or word.isdigit())
        ]
        if words:
            phrase = " ".join(words[:8])
            if phrase not in groups:
                groups.append(phrase)
    return groups[:6]


def expand_search_queries(hypothesis, max_queries=6):
    """Generate diverse broad and focused searches while preserving the original query."""
    original = " ".join(str(hypothesis or "").split())
    if not original:
        return []

    keywords = extract_keywords(original, limit=12)
    groups = extract_concept_groups(original)
    queries = [original[:500]]

    # Reserve slots for at least one relationship query and synonym variant.
    group_budget = max(1, min(len(groups), max(1, int(max_queries) - 3)))
    queries.extend(group[:180] for group in groups[:group_budget])

    # Preserve the main relationship between the first two distinct clauses.
    if len(groups) >= 2:
        queries.append(f"{groups[0]} {groups[1]}"[:300])

    # Add curated scientific synonyms when a recognized concept appears in a clause.
    for group in groups:
        lower_group = group.lower()
        for canonical, alternatives in SYNONYMS.items():
            if canonical in lower_group:
                for alternative in alternatives:
                    queries.append(
                        re.sub(re.escape(canonical), alternative, group, flags=re.IGNORECASE)[:180]
                    )

    # Add further concept combinations if query slots remain.
    for index, first_group in enumerate(groups[:4]):
        for second_group in groups[index + 2:4]:
            queries.append(f"{first_group} {second_group}"[:300])

    # Pair salient extracted terms as a final fallback for single-clause hypotheses.
    for index, first in enumerate(keywords[:6]):
        for second in keywords[index + 1:8]:
            if first != second:
                queries.append(f"{first} {second}"[:180])

    unique = []
    seen = set()
    for query in queries:
        normalized = " ".join(query.casefold().split())
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique.append(query)
        if len(unique) >= max(1, min(int(max_queries), 10)):
            break
    return unique


def detect_research_domains(text):
    """Classify content into one or more broad research domains."""
    value = str(text or "").lower()
    vocabularies = {
        "Medicine and health": (
            "clinical", "patient", "disease", "health", "diagnosis", "therapy",
            "medical", "mortality", "diabetes", "cardiovascular", "treatment",
        ),
        "Technology and computer science": (
            "algorithm", "software", "machine learning", "artificial intelligence",
            "computer", "network", "cybersecurity", "deep learning", "computational",
        ),
        "Agriculture and food systems": (
            "agriculture", "crop", "soil", "livestock", "irrigation", "harvest",
            "fertilizer", "food security", "plant disease",
        ),
        "Environmental science": (
            "environment", "climate", "pollution", "particulate", "ecosystem",
            "emission", "biodiversity", "air quality",
        ),
        "Engineering": (
            "engineering", "mechanical", "electrical", "civil", "materials",
            "structural", "manufacturing", "robotics",
        ),
        "Economics and social science": (
            "economic", "economics", "employment", "labor", "labour", "social",
            "education", "income", "policy", "survey",
        ),
        "Biological and life sciences": (
            "biological", "molecular", "cellular", "genetic", "protein",
            "organism", "biochemistry", "microbiology",
        ),
    }
    matches = [
        domain for domain, terms in vocabularies.items()
        if any(term in value for term in terms)
    ]
    return matches or ["Cross-disciplinary or domain not identified"]
