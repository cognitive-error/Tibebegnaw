/* ScholarAI graph presentation. Loaded before main.js. */
function researchGraphStyles() {
  const colors = {hypothesis:"#8bbcff",paper:"#93a8c1",concept:"#45d5e6",claim:"#f0c46a",research_gap:"#f18ba5",limitation:"#eaa36b",evidence:"#60d6a1",methodology:"#b3a0f5",finding:"#62d8b4",research_question:"#8bbcff",variable:"#a6c7ef",research_topic:"#e1f4ff"};
  const styles = [
    {selector:"node",style:{"shape":"ellipse","width":38,"height":38,"background-color":"#101e30","border-width":1.6,"border-color":"#45d5e6","label":"data(focusLabel)","color":"#e2e8f0","font-size":13,"text-wrap":"wrap","text-max-width":125,"text-valign":"bottom","text-margin-y":9,"text-halign":"center","text-background-color":"#080f1e","text-background-opacity":0.9,"text-background-padding":3,"min-zoomed-font-size":0,"overlay-opacity":0}},
    {selector:'node[type = "hypothesis"]',style:{"width":68,"height":68,"font-size":12,"font-weight":"bold"}},
    {selector:'node[type = "paper"]',style:{"width":32,"height":32}},
    {selector:"edge",style:{"width":1,"line-color":"#43a7c4","opacity":0.55,"curve-style":"bezier","target-arrow-shape":"triangle","target-arrow-color":"#43a7c4","arrow-scale":0.65,"label":"","overlay-opacity":0}},
    {selector:'edge[relation = "contradicts"], edge[relation = "challenges_claim"]',style:{"line-color":"#f08094","target-arrow-color":"#f08094","line-style":"dashed"}},
    {selector:'edge[relation = "supports_claim"], edge[relation = "corroborates"]',style:{"line-color":"#60d6a1","target-arrow-color":"#60d6a1"}},
    {selector:".ai-draft",style:{"border-style":"dashed","border-color":"#c6a3ff"}},
    {selector:'edge[relation = "ai_suggested"]',style:{"line-style":"dashed","line-color":"#c6a3ff","target-arrow-color":"#c6a3ff"}},
    {selector:".graph-dim",style:{"opacity":0.13}},
    {selector:".graph-neighbor",style:{"opacity":1}},
    {selector:".focus-center",style:{"width":62,"height":62,"border-width":3,"border-color":"#22d3ee","background-color":"#17334a","font-size":15,"font-weight":"bold","text-max-width":165}},
    {selector:"node:selected",style:{"border-width":3,"border-color":"#ffffff","background-color":"#21415a"}},
    {selector:"edge:selected",style:{"width":3,"opacity":1}}
  ];
  for (const [type,color] of Object.entries(colors)) styles.push({selector:'node[type = "'+type+'"]',style:{"border-color":color}});
  for (const [type,color] of Object.entries({exposure:"#79aaff",mechanism:"#45d5a3",outcome:"#f18ba5",population:"#b3a0f5",risk_factor:"#eaa36b",intervention:"#45d5e6",biomarker:"#e69ed2"})) styles.push({selector:'node[conceptType = "'+type+'"]',style:{"border-color":color}});
  return styles;
}
function researchGraphModeAllows(node, mode) {
  if (!mode || mode === "all") return true;
  const groups = {
    evidence:["claim","paper","evidence","finding"],
    gaps:["research_gap","limitation","claim","paper"],
    hypothesis:["hypothesis","methodology","variable","research_gap","research_question"],
    citations:["paper"]
  };
  return (groups[mode] || []).includes(node.type);
}
