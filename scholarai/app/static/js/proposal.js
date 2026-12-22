// Proposal generation is explicit: no extra AI calls during investigation.
(() => {
  const button = document.getElementById("generate-proposal");
  const status = document.getElementById("proposal-status");
  const output = document.getElementById("proposal-output");
  let report = null;
  let generation = 0;
  const originalRender = renderResults;
  renderResults = function(data) {
    generation++;
    report = data;
    output.replaceChildren();
    status.textContent = "";
    button.disabled = !data.papers_analyzed;
    if (button.disabled) status.textContent = "An investigation with analyzed papers is required.";
    return originalRender(data);
  };
  button.addEventListener("click", async () => {
    if (!report || !report.papers_analyzed || button.disabled) return;
    const current = ++generation;
    button.disabled = true;
    output.replaceChildren();
    status.textContent = "Generating your research proposal…";
    // Send only the evidence summary, gap nodes and citation metadata.
    const compact = {
      research_idea: report.research_idea, summary: report.summary,
      verdict: report.verdict, papers_analyzed: report.papers_analyzed,
      supporting_evidence: report.supporting_evidence,
      opposing_evidence: report.opposing_evidence, mixed_evidence: report.mixed_evidence,
      limitations: report.limitations, references: report.references,
      knowledge_graph: {nodes: (report.knowledge_graph?.nodes || [])
        .filter(n => n.type === "research_gap" || n.type === "limitation")
        .map(n => ({type: n.type, label: n.label, description: n.description,
          sources: (n.sources || []).map(s => ({title: s.title}))}))}
    };
    try {
      const response = await fetch("/api/proposal", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({report: compact})
      });
      const data = await readJsonResponse(response);
      if (!response.ok) throw new Error(data.error || "Proposal generation failed.");
      if (current !== generation) return;
      for (const [key, value] of Object.entries(data.sections || {})) {
        const section = document.createElement("section");
        section.className = "evidence-card";
        const heading = document.createElement("h4");
        heading.textContent = key.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
        const paragraph = document.createElement("p");
        paragraph.textContent = value;
        paragraph.style.whiteSpace = "pre-wrap";
        section.append(heading, paragraph);
        output.append(section);
      }
      if (data.references?.length) {
        const heading = document.createElement("h4");
        heading.textContent = "References from this investigation";
        output.append(heading);
        for (const ref of data.references) {
          const p = document.createElement("p");
          p.textContent = [ref.title, ref.authors, ref.year].filter(Boolean).join(" · ");
          if (/^https?:\/\//i.test(ref.url || "")) {
            const a = document.createElement("a");
            a.href = ref.url; a.target = "_blank"; a.rel = "noopener noreferrer";
            a.textContent = " Open paper"; p.append(a);
          }
          output.append(p);
        }
      }
      status.textContent = data.notice || "Draft generated. Verify before use.";
    } catch (error) {
      if (current === generation) status.textContent = error.message || "Proposal generation failed.";
    } finally {
      if (current === generation) button.disabled = false;
    }
  });
})();
