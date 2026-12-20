const researchForm = document.querySelector("#research-form");
const statusMessage = document.querySelector("#analysis-status");
const resultsSection = document.querySelector("#results");
const submitButton = researchForm?.querySelector('button[type="submit"]');

function makeText(tag, className, value) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = value ?? "";
  return element;
}

function renderList(container, items, emptyMessage) {
  container.replaceChildren();
  if (!Array.isArray(items) || items.length === 0) {
    container.append(makeText("p", "muted", emptyMessage));
    return;
  }

  for (const item of items) {
    if (typeof item === "string") {
      container.append(makeText("p", "muted", item));
      continue;
    }
    if (!item || typeof item !== "object") continue;

    const card = makeText("article", "evidence-card", "");
    card.append(makeText("h4", "", item.title || item.name || "Paper details unavailable"));
    if (item.authors) card.append(makeText("p", "muted", item.authors));

    const categories = Array.isArray(item.research_categories)
      ? item.research_categories.join(" · ") : "";
    const metadata = [
      item.relevance_level ? "Relevance: " + item.relevance_level : "",
      Number.isFinite(item.relevance_score) ? "Score: " + item.relevance_score + "/100" : "",
      item.study_type || "",
      categories,
    ].filter(Boolean).join(" | ");
    if (metadata) card.append(makeText("p", "muted", metadata));

    const details = item.reason || item.quality_notes || item.summary || item.abstract;
    if (details) card.append(makeText("p", "", details));
    if (item.study_design) {
      card.append(makeText("p", "muted", "Study design: " + item.study_design));
    }
    if (item.url) {
      const link = document.createElement("a");
      link.href = item.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Open source";
      card.append(link);
    }
    container.append(card);
  }
}

function renderResults(data) {
  const summary = document.querySelector("#result-summary");
  const verdict = document.querySelector("#result-verdict");
  const retrievalStatus = document.querySelector("#retrieval-status");
  const supporting = document.querySelector("#supporting-evidence");
  const opposing = document.querySelector("#opposing-evidence");
  const mixed = document.querySelector("#mixed-evidence");
  const limitations = document.querySelector("#study-limitations");
  const assessments = document.querySelector("#paper-assessments");
  const references = document.querySelector("#references");

  summary.textContent = data.summary || "The investigation is complete.";
  verdict.textContent = data.verdict || "Inconclusive";
  verdict.dataset.verdict = (data.verdict || "inconclusive").toLowerCase();

  const retrieval = data.retrieval || {};
  const screening = data.screening || {};
  const sourceNames = Array.isArray(retrieval.sources) ? retrieval.sources.join(", ") : "";
  const retrieved = Number.isFinite(data.papers_retrieved) ? data.papers_retrieved : 0;
  const selected = Number.isFinite(data.papers_selected) ? data.papers_selected : 0;
  const analyzed = Number.isFinite(data.papers_analyzed) ? data.papers_analyzed : 0;
  retrievalStatus.textContent =
    "Retrieved " + retrieved + "; selected " + selected + "; analyzed " + analyzed + ". " +
    "Screening: " + (screening.direct || 0) + " direct, " +
    (screening.partial || 0) + " partial, " + (screening.weak || 0) + " weak. " +
    (sourceNames ? "Sources: " + sourceNames + ". " : "") +
    (Array.isArray(retrieval.extracted_keywords) && retrieval.extracted_keywords.length
      ? "Extracted keywords: " + retrieval.extracted_keywords.join(", ") + ". " : "") +
    (Array.isArray(retrieval.research_domains) && retrieval.research_domains.length
      ? "Detected research domains: " + retrieval.research_domains.join(", ") + ". " : "") +
    (Array.isArray(retrieval.queries) && retrieval.queries.length
      ? "Expanded search queries: " + retrieval.queries.join("; ") + ". " : "") +
    (retrieval.note ? "API note: " + retrieval.note : "");

  renderList(supporting, data.supporting_evidence, "No clear supporting evidence was identified.");
  renderList(opposing, data.opposing_evidence, "No clear opposing evidence was identified.");
  renderList(mixed, data.mixed_evidence, "No mixed or inconclusive evidence was identified.");
  renderList(limitations, data.limitations, "No additional limitations were returned.");
  renderList(assessments, data.paper_assessments, "No paper assessments were available.");
  renderList(references, data.references, "No references were used in the analysis.");
  resultsSection.hidden = false;
  resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

if (researchForm && statusMessage) {
  researchForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const idea = document.querySelector("#research-idea")?.value.trim();

    if (!idea) {
      statusMessage.textContent = "Enter a research question or hypothesis first.";
      return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Investigating…";
    statusMessage.textContent =
      "Searching multiple queries, screening papers, categorizing studies, and analyzing relevant abstracts…";
    resultsSection.hidden = true;

    try {
      const response = await fetch("/api/investigate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ research_idea: idea }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "The investigation failed.");
      renderResults(data);
      statusMessage.textContent =
        "Investigation completed. Review relevance screening, paper categories, evidence, and limitations.";
    } catch (error) {
      statusMessage.textContent = error.message || "Could not complete the investigation. Please try again.";
    } finally {
      submitButton.disabled = false;
      submitButton.textContent = "Investigate";
    }
  });
}
