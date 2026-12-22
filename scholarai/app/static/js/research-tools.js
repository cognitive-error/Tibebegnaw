// Explicit actions only: no extra AI calls during investigation.
(() => {
  const buttons = [...document.querySelectorAll("[data-research-tool]")];
  const gapSelect = document.getElementById("research-tool-gap");
  const status = document.getElementById("research-tools-status");
  const output = document.getElementById("research-tools-output");
  let report = null, generation = 0, gaps = [];
  const originalRender = renderResults;
  function enable(value) { buttons.forEach(b => { b.disabled = !value; }); }
  enable(false);
  renderResults = function(data) {
    generation++;
    report = data;
    gaps = (data.knowledge_graph?.nodes || []).filter(n => n.type === "research_gap" || n.type === "limitation");
    gapSelect.replaceChildren(new Option("Entire investigation", ""));
    gaps.forEach((g, i) => gapSelect.add(new Option(g.label || g.description || "Research gap", String(i))));
    output.replaceChildren();
    status.textContent = data.papers_analyzed ? "" : "Analyze evidence first.";
    enable(Boolean(data.papers_analyzed));
    return originalRender(data);
  };
  for (const button of buttons) button.addEventListener("click", async () => {
    if (!report || !report.papers_analyzed || button.disabled) return;
    const current = ++generation;
    const compact = {};
    for (const key of ["research_idea", "summary", "verdict", "papers_analyzed", "supporting_evidence",
      "opposing_evidence", "mixed_evidence", "limitations", "references"]) compact[key] = report[key];
    compact.knowledge_graph = {nodes: gaps.map(g => ({type:g.type, label:g.label, description:g.description}))};
    const gap = gapSelect.value === "" ? null : gaps[Number(gapSelect.value)];
    enable(false);
    output.replaceChildren();
    status.textContent = "Generating research draft…";
    try {
      const response = await fetch("/api/research-tools", {method:"POST",
        headers:{"Content-Type":"application/json"}, body:JSON.stringify({
          action:button.dataset.researchTool, report:compact,
          gap:gap ? {label:gap.label, description:gap.description, type:gap.type} : null
        })});
      const data = await readJsonResponse(response);
      if (!response.ok) throw new Error(data.error || "Research tool failed.");
      if (current !== generation) return;
      document.dispatchEvent(new CustomEvent("scholarai:research-draft", {
        detail: { action: button.dataset.researchTool, gap, sections: data.sections || {} }
      }));
      for (const [key, value] of Object.entries(data.sections || {})) {
        const section = document.createElement("section");
        section.className = "evidence-card";
        const heading = document.createElement("h4");
        heading.textContent = key.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
        const p = document.createElement("p"); p.textContent = value; p.style.whiteSpace = "pre-wrap";
        section.append(heading, p); output.append(section);
      }
      if (data.references?.length) {
        const h = document.createElement("h4"); h.textContent = "References from this investigation"; output.append(h);
        for (const ref of data.references) {
          const p = document.createElement("p"); p.textContent = [ref.title, ref.authors, ref.year].filter(Boolean).join(" · ");
          if (["http:", "https:"].some(protocol => { try { return new URL(ref.url).protocol === protocol; } catch { return false; } })) {
            const a = document.createElement("a"); a.href = ref.url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.textContent = " Open paper"; p.append(a);
          }
          output.append(p);
        }
      }
      status.textContent = data.notice || "Draft generated. Verify before use.";
    } catch (error) {
      if (current === generation) status.textContent = error.message || "Research tool failed.";
    } finally { if (current === generation) enable(true); }
  });
})();
