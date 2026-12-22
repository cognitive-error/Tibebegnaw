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
    window.resetFocusedResearchGraph?.();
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
    if (knowledgeNetwork) requestAnimationFrame(() => { knowledgeNetwork.resize(); window.fitFocusedResearchGraph?.(); });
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
        button.onclick = () => { window.focusResearchNode?.(other.id()); };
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
    window.focusResearchNode?.(id);
  });
  refresh();
})();

/* Focused explorer: keep the complete graph in Cytoscape; only the current
   neighborhood is rendered. Filters and exports still operate on real data. */
(() => {
  const $ = id => document.getElementById(id);
  const panel = $("knowledge-map-panel"), workspace = panel?.querySelector(".research-graph-workspace");
  if (!workspace) return;
  const bar = document.createElement("div");
  bar.className = "focus-navigation";
  const back = document.createElement("button"), home = document.createElement("button"),
    expand = document.createElement("button"), collapse = document.createElement("button"),
    crumb = document.createElement("span");
  for (const [button, label] of [[back,"Back"],[home,"Overview"],[expand,"More connections"],[collapse,"Collapse"]]) {
    button.type = "button"; button.textContent = label; bar.append(button);
  }
  crumb.className = "focus-breadcrumb"; crumb.setAttribute("aria-live","polite"); bar.prepend(crumb);
  workspace.before(bar);
  let network = null, focus = null, history = [], limit = 10, root = null;
  const short = (s, max = 28) => {
    s = String(s || "").replace(/\s+/g," ").trim();
    if (s.length <= max) return s;
    return s.slice(0,max-1).replace(/\s+\S*$/,"") + "…";
  };
  function sync() {
    if (network === knowledgeNetwork) return;
    network = knowledgeNetwork;
    focus = null; history = []; limit = 10;
    if (!network) return;
    const nodes = network.nodes();
    root = nodes.filter(n => n.data("type") === "hypothesis").first().id() ||
      nodes.filter(n => n.data("type") === "research_topic").first().id() || nodes.first().id();
    focus = root;
  }
  function matches(n) {
    const d = n.data(), type = $("knowledge-type-filter")?.value || "all",
      stance = $("knowledge-stance-filter")?.value || "all", mode = $("graph-mode")?.value || "all",
      query = ($("knowledge-search")?.value || "").trim().toLowerCase();
    const sources = (d.sources || []).map(s => [s.title,s.authors,s.year].join(" ")).join(" ");
    return (type === "all" || d.type === type) && (stance === "all" || d.stance === stance) &&
      researchGraphModeAllows(d, mode) &&
      (!query || [d.label,d.description,sources].join(" ").toLowerCase().includes(query));
  }
  function rank(n, mode) {
    const t = n.data("type"), order = mode === "evidence" ?
      ["claim","evidence","finding","paper","hypothesis","concept"] :
      mode === "gaps" ? ["research_gap","limitation","claim","concept","paper"] :
      ["claim","concept","research_gap","limitation","evidence","finding","paper"];
    const i = order.indexOf(t); return i < 0 ? 20 : i;
  }
  function fit() {
    if (!network) return;
    const visible = network.elements().filter(e => e.visible());
    if (visible.length) network.fit(visible, 45);
  }
  window.fitFocusedResearchGraph = fit;
  function render() {
    sync();
    if (!network || !focus) return;
    const cy = network, center = cy.getElementById(focus);
    if (!center.length) return;
    const mode = $("graph-mode")?.value || "all", relation = $("graph-relation")?.value || "";
    const query = ($("knowledge-search")?.value || "").trim();
    let candidates;
    if (query || $("knowledge-type-filter")?.value !== "all" || $("knowledge-stance-filter")?.value !== "all" || mode !== "all") {
      candidates = cy.nodes().filter(n => n.id() !== focus && matches(n)).toArray();
    } else {
      candidates = center.connectedEdges().filter(e => !relation || e.data("relation") === relation)
        .map(e => e.source().id() === focus ? e.target() : e.source());
    }
    const unique = [...new Map(candidates.map(n => [n.id(),n])).values()];
    unique.sort((a,b) => {
      const adjacent = n => center.edgesWith(n).length ? 0 : 1;
      return adjacent(a)-adjacent(b) || rank(a,mode)-rank(b,mode) || a.id().localeCompare(b.id());
    });
    const shown = unique.slice(0,limit), ids = new Set([focus,...shown.map(n=>n.id())]);
    cy.elements().hide();
    cy.nodes().forEach(n => {
      n.data("focusLabel", short(n.data("label"), n.id() === focus ? 36 : 26));
      n.removeClass("focus-center");
      if (ids.has(n.id())) n.show();
    });
    center.addClass("focus-center");
    cy.edges().forEach(e => {
      if (ids.has(e.source().id()) && ids.has(e.target().id()) && (e.source().id() === focus || e.target().id() === focus) && (!relation || e.data("relation") === relation) &&
          (mode !== "citations" || e.data("relation") === "cites")) e.show();
    });
    // Fixed radial slots keep text labels separated; outer ring used for expanded views.
    center.position({x:0,y:0});
    shown.forEach((n,i) => {
      const ring = Math.floor(i/10), count = Math.min(10,shown.length-ring*10);
      const angle = -Math.PI/2 + (i%10)*2*Math.PI/count + (ring%2)*0.2;
      const radius = 250 + ring*190;
      n.position({x:Math.cos(angle)*radius,y:Math.sin(angle)*radius});
    });
    cy.elements().unselect(); center.select();
    crumb.textContent = [...history,focus].map(id=>short(cy.getElementById(id).data("label"),24)).join(" › ");
    back.disabled = !history.length; home.disabled = focus === root && !history.length;
    expand.disabled = unique.length <= limit; collapse.disabled = limit <= 10;
    $("graph-mode-status").textContent = shown.length + " of " + unique.length + " available connections or matches shown";
    fit();
  }
  window.renderFocusedResearchGraph = render;
  window.focusResearchNode = id => {
    sync(); if (!network?.getElementById(id).length) return;
    if (id !== focus) { history.push(focus); focus = id; }
    limit = 10;
    for (const id of ["knowledge-search","graph-relation"]) $(id).value = "";
    $("knowledge-type-filter").value = "all"; $("knowledge-stance-filter").value = "all";
    render();
    showKnowledgeDetails(network.getElementById(id).data(),false);
  };
  window.resetFocusedResearchGraph = () => {
    sync(); if (!network) return;
    history = []; focus = root; limit = 10;
    $("knowledge-search").value = ""; $("graph-relation").value = "";
    $("knowledge-type-filter").value = "all"; $("knowledge-stance-filter").value = "all"; $("graph-mode").value = "all";
    $("knowledge-node-details").classList.remove("inspector-open"); render();
  };
  back.onclick = () => { if (history.length) { focus = history.pop(); limit = 10; render(); showKnowledgeDetails(network.getElementById(focus).data(),false); } };
  home.onclick = () => window.resetFocusedResearchGraph();
  expand.onclick = () => { limit += 10; render(); };
  collapse.onclick = () => { limit = 10; render(); };
})();
