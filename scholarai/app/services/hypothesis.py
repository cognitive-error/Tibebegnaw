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
    "lower", "compared", "among", "using", "based", "study", "studies",
    "investigate", "investigates", "investigated", "impact", "impacts",
    "effect", "effects", "relationship", "role", "potential", "may", "can",
}
CLAUSE_SPLIT = re.compile(
    r"\\b(?:and|while|whereas|through|via|among|compared with|versus|vs)\\b|[,;:]",
    re.IGNORECASE,
)
TOKEN = re.compile(r"[a-zA-Z][a-zA-Z0-9.+-]*")


def extract_keywords(hypothesis, limit=12):
    """Extract transparent candidate concepts from a hypothesis without an NLP dependency."""
    text = " ".join(str(hypothesis or "").split())
    if not text:
        return []
    normalized = text.lower()
    tokens = [t.lower() for t in TOKEN.findall(text)]
    candidates = []
    # Preserve scientific identifiers and multi-word noun-like phrases.
    for match in re.finditer(r"(?<!\\w)[a-zA-Z0-9.+-]+(?:\\s+[a-zA-Z][a-zA-Z0-9.+-]*){0,3}", text):
        phrase = " ".join(match.group(0).lower().split()).strip(" .+-")
        words = phrase.split()
        if not phrase or all(w in STOPWORDS for w in words) or len(phrase) < 3:
            continue
        if len(words) == 1 and (words[0] in STOPWORDS or len(words[0]) < 4):
            continue
        if phrase not in candidates:
            candidates.append(phrase)
    # Prefer specific phrases; retain salient single scientific terms.
    scored = []
    for phrase in candidates:
        words = phrase.split()
        specificity = min(len(words), 4) * 2
        frequency = normalized.count(phrase)
        numeric_bonus = 2 if any(ch.isdigit() for ch in phrase) else 0
        scored.append((specificity + frequency + numeric_bonus, len(words), phrase))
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
    """Split the hypothesis into broad clause-level concepts for query combinations."""
    clauses = [c.strip(" .") for c in CLAUSE_SPLIT.split(str(hypothesis or "")) if c.strip(" .")]
    groups = []
    for clause in clauses:
        words = [w.lower() for w in TOKEN.findall(clause)]
        useful = [w for w in words if w not in STOPWORDS and len(w) > 2]
        if useful:
            phrase = " ".join(useful[:7])
            if phrase not in groups:
                groups.append(phrase)
    return groups[:6]


def expand_search_queries(hypothesis, max_queries=6):
    """Build bounded, diverse search strings while retaining the original hypothesis."""
    original = " ".join(str(hypothesis or "").split())
    if not original:
        return []
    keywords = extract_keywords(original, limit=12)
    groups = extract_concept_groups(original)
    queries = [original[:500]]
    # Shorter phrase-level searches improve recall when the full sentence is too restrictive.
    for group in groups:
        if len(group) >= 3:
            queries.append(group[:180])
    # Pair the most salient concepts to cover exposure/outcome and mechanism/population angles.
    for i in range(min(len(keywords), 5)):
        for j in range(i + 1, min(len(keywords), 7)):
            phrase = f"{keywords[i]} {keywords[j]}"
            if len(phrase) >= 8:
                queries.append(phrase[:180])
            if len(queries) >= max_queries * 3:
                break
        if len(queries) >= max_queries * 3:
            break
    unique, seen = [], set()
    for query in queries:
        key = " ".join(query.casefold().split())
        if key and key not in seen:
            seen.add(key)
            unique.append(query)
        if len(unique) >= max(1, min(int(max_queries), 10)):
            break
    return unique


def detect_research_domains(text):
    """Return content-based research domains; papers may belong to multiple domains."""
    value = str(text or "").lower()
    terms = {
        "Medicine and health": ("clinical", "patient", "disease", "health", "diagnosis", "therapy", "medical", "mortality", "diabetes", "cardiovascular"),
        "Technology and computer science": ("algorithm", "software", "machine learning", "artificial intelligence", "computer", "network", "cybersecurity", "deep learning", "computational"),
        "Agriculture and food systems": ("agriculture", "crop", "soil", "livestock", "irrigation", "harvest", "fertilizer", "food security", "plant disease"),
        "Environmental science": ("environment", "climate", "pollution", "particulate", "ecosystem", "emission", "biodiversity", "air quality"),
        "Engineering": ("engineering", "mechanical", "electrical", "civil", "materials", "structural", "manufacturing", "robotics"),
        "Economics and social science": ("economic", "economics", "employment", "labor", "labour", "social", "education", "income", "policy", "survey"),
        "Biological and life sciences": ("biological", "molecular", "cellular", "genetic", "protein", "organism", "biochemistry", "microbiology"),
    }
    matches = [domain for domain, vocabulary in terms.items() if any(term in value for term in vocabulary)]
    return matches or ["Cross-disciplinary or domain not identified"]
