/* Workspace controls; all AI actions reuse the existing research tools route. */
(() => {
  const $ = id => document.getElementById(id);
  const panel = $("knowledge-map-panel"), details = $("knowledge-node-details");
  const mode = $("graph-mode"), relation = $("graph-relation");
  if (!panel || !details) return;
  const refresh = () => {
    const graph = typeof currentKnowledgeGraph !== "undefined" ? currentKnowledgeGraph : null;
    const previous = relation.value;
    relation.replaceChildren(new Option("All relationships", ""));
    for (const rel of [...new Set((graph?.edges || []).map(e => e.relation).filter(Boolean))].sort())
      relation.add(new Option(rel.replaceAll("_", " "), rel));
    relation.value = [...relation.options].some(o => o.value === previous) ? previous : "";
  };
  window.refreshResearchWorkspace = refresh;
  const update = () => {
    applyKnowledgeGraphFilters();
    const count = knowledgeNetwork ? knowledgeNetwork.nodes().filter(n => n.visible()).length : 0;
    $("graph-mode-status").textContent = mode.value === "citations" && !knowledgeNetwork?.edges().some(e => e.data("relation") === "cites")
      ? "No verified citation links are available in this investigation." : count + " visible nodes";
  };
  mode.addEventListener("change", update);
  relation.addEventListener("change", update);
  $("graph-zoom-in").onclick = () => zoom(1.3);
  $("graph-zoom-out").onclick = () => zoom(1/1.3);
  function zoom(factor) {
    if (!knowledgeNetwork) return;
    const cy = knowledgeNetwork, z = Math.max(cy.minZoom(), Math.min(cy.maxZoom(), cy.zoom()*factor));
    cy.zoom({level:z, renderedPosition:{x:cy.width()/2,y:cy.height()/2}});
  }
  $("graph-reset").onclick = () => {
    if (!knowledgeNetwork) return;
    knowledgeNetwork.elements().removeClass("graph-dim graph-neighbor");
    knowledgeNetwork.layout({name:"cose", animate:true, animationDuration:500, fit:true, padding:50, nodeRepulsion:12000, idealEdgeLength:145, numIter:1000}).run();
  };
  $("graph-fullscreen").onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (panel.requestFullscreen) await panel.requestFullscreen();
      else throw new Error("Fullscreen unavailable");
    } catch { $("graph-mode-status").textContent = "Fullscreen is unavailable in this browser."; }
  };
  document.addEventListener("fullscreenchange", () => {
    $("graph-fullscreen").textContent = document.fullscreenElement === panel ? "Exit fullscreen" : "Fullscreen";
    if (knowledgeNetwork) requestAnimationFrame(() => { knowledgeNetwork.resize(); knowledgeNetwork.fit(undefined, 45); });
  });
  // Extend the existing source inspector without replacing its evidence rendering.
  const original = showKnowledgeDetails;
  showKnowledgeDetails = function(item, isEdge = false) {
    original(item, isEdge);
    details.classList.add("inspector-open");
    const close = document.createElement("button");
    close.type = "button"; close.className = "inspector-close"; close.textContent = "Close inspector";
    close.onclick = () => { details.classList.remove("inspector-open"); knowledgeNetwork?.elements().removeClass("graph-dim graph-neighbor"); };
    details.prepend(close);
    if (isEdge || !item) return;
    const node = knowledgeNetwork?.getElementById(item.id);
    if (node?.length) {
      const connections = document.createElement("div");
      const heading = document.createElement("h4"); heading.textContent = "Connected entities"; connections.append(heading);
      node.connectedEdges().forEach(edge => {
        const other = edge.source().id() === item.id ? edge.target() : edge.source();
        const button = document.createElement("button"); button.type = "button"; button.className = "inspector-link";
        button.textContent = edge.data("label") + " · " + other.data("label");
        button.onclick = () => { knowledgeNetwork.elements().unselect(); other.select(); other.emit("tap"); knowledgeNetwork.animate({center:{eles:other}}, {duration:250}); };
        connections.append(button);
      });
      details.append(connections);
    }
    if (item.type === "research_gap" || item.type === "limitation") {
      for (const [action,label] of [["hypotheses","Generate hypothesis"],["methodology","Generate methodology"],["critic","Critique gap"],["recommendations","Research recommendations"]]) {
        const button = document.createElement("button"); button.type = "button"; button.className = "inspector-link"; button.textContent = label;
        button.onclick = () => {
          const select = $("research-tool-gap");
          const index = [...select.options].findIndex(o => o.textContent === item.label);
          if (index < 1) { $("graph-mode-status").textContent = "Select this gap in Research intelligence tools."; return; }
          select.selectedIndex = index;
          const tool = document.querySelector('[data-research-tool="'+action+'"]');
          if (tool && !tool.disabled) { tool.click(); $("research-tools-panel").scrollIntoView({behavior:"smooth"}); }
        };
        details.append(button);
      }
    }
  };
  // Drafts are session-local and explicitly marked as AI suggestions, never evidence.
  let draftSequence = 0;
  document.addEventListener("scholarai:research-draft", event => {
    const {action, gap, sections} = event.detail || {};
    if (!gap || !sections || !knowledgeNetwork || !currentKnowledgeGraph) return;
    const graph = currentKnowledgeGraph;
    const source = (graph.nodes || []).find(n => n.type === gap.type && n.label === gap.label);
    if (!source) return;
    const kinds = {hypotheses:"hypothesis", methodology:"methodology", critic:"limitation", recommendations:"research_question"};
    const kind = kinds[action];
    if (!kind) return;
    const id = "ai_draft_" + (++draftSequence);
    const title = {hypotheses:"AI hypothesis draft", methodology:"AI methodology draft", critic:"AI critique draft", recommendations:"AI recommendations draft"}[action];
    const description = Object.entries(sections).map(([k,v]) => k.replaceAll("_"," ") + ": " + String(v)).join("\\n");
    const node = {id, type:kind, label:title, description, origin:"ai_generated", sources:[]};
    const edge = {id:id+"_link", source:source.id, target:id, relation:"ai_suggested", evidence:"AI-generated suggestion; not verified evidence.", sources:[]};
    graph.nodes.push(node); graph.edges.push(edge);
    const cy = knowledgeNetwork;
    const pos = cy.getElementById(source.id).position();
    cy.add({group:"nodes",data:node,position:{x:pos.x+110,y:pos.y+70}});
    cy.add({group:"edges",data:{...edge,label:"AI suggestion"}});
    cy.getElementById(id).addClass("ai-draft");
    mode.value = "all"; relation.value = "";
    $("knowledge-search").value = ""; $("knowledge-type-filter").value = "all"; $("knowledge-stance-filter").value = "all";
    refresh(); update();
    cy.elements().unselect(); cy.getElementById(id).select().emit("tap");
  });
  refresh();
})();
