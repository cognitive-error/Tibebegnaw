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
    const card = makeText("article", "evidence-card", "");
    const title = item.title || item.name || "Untitled paper";
    card.append(makeText("h4", "", title));
    if (item.authors) card.append(makeText("p", "muted", item.authors));
    if (item.summary || item.abstract || item.reason) {
      card.append(makeText("p", "", item.summary || item.abstract || item.reason));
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
  const references = document.querySelector("#references");

  summary.textContent = data.summary || "The investigation is complete.";
  verdict.textContent = data.verdict || "Inconclusive";
  verdict.dataset.verdict = (data.verdict || "inconclusive").toLowerCase();

  const retrieval = data.retrieval || {};
  const sourceNames = Array.isArray(retrieval.sources) ? retrieval.sources.join(", ") : "";
  const retrieved = Number.isFinite(data.papers_retrieved) ? data.papers_retrieved : 0;
  const analyzed = Number.isFinite(data.papers_analyzed) ? data.papers_analyzed : 0;
  retrievalStatus.textContent =
    `Retrieved ${retrieved} paper(s); analyzed ${analyzed} abstract(s).` +
    (sourceNames ? ` Sources searched: ${sourceNames}.` : "") +
    (retrieval.note ? ` API note: ${retrieval.note}` : "");

  renderList(supporting, data.supporting_evidence, "No clear supporting evidence was identified.");
  renderList(opposing, data.opposing_evidence, "No clear opposing evidence was identified.");
  renderList(mixed, data.mixed_evidence, "No mixed or inconclusive evidence was identified.");
  renderList(limitations, data.limitations, "No additional limitations were returned.");
  renderList(references, data.references, "No references were returned.");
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
    statusMessage.textContent = "Searching ScholarXIV's enabled research sources, then asking Gemini to evaluate the retrieved abstracts…";
    resultsSection.hidden = true;

    try {
      const response = await fetch("/api/investigate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ research_idea: idea }),
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "The investigation failed.");
      }

      renderResults(data);
      statusMessage.textContent = "Investigation completed. Review the evidence, retrieval coverage, and limitations below.";
    } catch (error) {
      statusMessage.textContent = error.message || "Could not complete the investigation. Please try again.";
    } finally {
      submitButton.disabled = false;
      submitButton.textContent = "Investigate";
    }
  });
}
