from app.services.knowledge_graph import assemble_knowledge_graph


def _paper(title, year="2024"):
    return {
        "title": title,
        "abstract": f"Abstract for {title}.",
        "authors": "A. Researcher",
        "year": year,
        "url": "https://example.org/" + title.lower().replace(" ", "-"),
        "doi": "",
        "relevance_level": "direct",
        "study_type": "Observational study",
    }


def test_knowledge_graph_links_concepts_claims_and_gaps_to_trusted_papers():
    papers = [
        _paper("PM2.5 exposure and inflammation"),
        _paper("Inflammation and cardiovascular outcomes", "2023"),
    ]
    analysis = {
        "concepts": [
            {
                "name": "PM2.5 exposure",
                "type": "exposure",
                "description": "Fine particulate matter exposure.",
                "paper_titles": ["PM2.5 exposure and inflammation"],
            },
            {
                "name": "Systemic inflammation",
                "type": "mechanism",
                "description": "Inflammatory pathways discussed in the abstracts.",
                "paper_titles": [
                    "PM2.5 exposure and inflammation",
                    "Inflammation and cardiovascular outcomes",
                ],
            },
        ],
        "claims": [
            {
                "claim": "PM2.5 exposure is associated with systemic inflammation.",
                "stance": "supporting",
                "confidence": "moderate",
                "evidence": "The abstract reports an association.",
                "paper_titles": [
                    "PM2.5 exposure and inflammation",
                    "A fabricated paper that was not retrieved",
                ],
            }
        ],
        "relationships": [
            {
                "source_concept": "PM2.5 exposure",
                "target_concept": "Systemic inflammation",
                "relation": "associated_with",
                "evidence": "The supplied abstract reports an association.",
                "confidence": "moderate",
                "paper_titles": ["PM2.5 exposure and inflammation"],
            }
        ],
        "paper_relationships": [
            {
                "source_paper": "PM2.5 exposure and inflammation",
                "target_paper": "Inflammation and cardiovascular outcomes",
                "relationship": "extends",
                "evidence": "The second paper investigates a downstream outcome.",
                "confidence": "moderate",
            },
            {
                "source_paper": "PM2.5 exposure and inflammation",
                "target_paper": "A fabricated paper",
                "relationship": "contradicts",
                "evidence": "This untrusted citation must be rejected.",
            },
        ],
        "limitations": [
            {
                "limitation": "The study design cannot establish causality.",
                "why_it_matters": "The finding should be interpreted as an association.",
                "paper_titles": ["PM2.5 exposure and inflammation"],
            }
        ],
        "research_gaps": [
            {
                "gap": "Long-term causal effects remain uncertain.",
                "why_it_matters": "The available abstract describes association rather than causation.",
                "paper_titles": ["Inflammation and cardiovascular outcomes"],
            }
        ],
    }

    graph = assemble_knowledge_graph(
        "Does PM2.5 increase cardiovascular risk through inflammation?",
        papers,
        analysis,
    )

    node_types = [node["type"] for node in graph["nodes"]]
    assert node_types.count("hypothesis") == 1
    assert node_types.count("paper") == 2
    assert node_types.count("concept") == 2
    assert node_types.count("claim") == 1
    assert node_types.count("research_gap") == 1
    assert node_types.count("limitation") == 1
    assert graph["summary"]["paper_relationships"] == 1
    assert graph["summary"]["limitations"] == 1
    assert graph["summary"]["connections"] >= 9

    all_sources = [
        source["title"]
        for node in graph["nodes"]
        for source in node.get("sources", [])
    ] + [
        source["title"]
        for edge in graph["edges"]
        for source in edge.get("sources", [])
    ]
    assert "A fabricated paper that was not retrieved" not in all_sources
    assert "A fabricated paper" not in all_sources
    assert set(all_sources).issubset({paper["title"] for paper in papers})


def test_knowledge_graph_ignores_unverifiable_concepts_and_relationships():
    graph = assemble_knowledge_graph(
        "A hypothesis",
        [_paper("Known paper")],
        {
            "concepts": [
                {"name": "Unsupported concept", "paper_titles": ["Unknown paper"]},
            ],
            "relationships": [
                {
                    "source_concept": "Unsupported concept",
                    "target_concept": "Missing concept",
                    "relation": "may_cause",
                    "paper_titles": ["Unknown paper"],
                }
            ],
        },
    )

    assert [node["type"] for node in graph["nodes"]] == ["hypothesis", "paper"]
    assert len(graph["edges"]) == 1
    assert graph["edges"][0]["relation"] == "retrieved_for_hypothesis"


def test_knowledge_graph_normalizes_unsupported_relationship_labels():
    papers = [_paper("Research paper")]
    graph = assemble_knowledge_graph(
        "Hypothesis",
        papers,
        {
            "concepts": [
                {"name": "Concept A", "paper_titles": ["Research paper"]},
                {"name": "Concept B", "paper_titles": ["Research paper"]},
            ],
            "relationships": [
                {
                    "source_concept": "Concept A",
                    "target_concept": "Concept B",
                    "relation": "invented_relation",
                    "evidence": "Abstract-based explanation.",
                    "paper_titles": ["Research paper"],
                }
            ],
        },
    )

    assert any(edge["relation"] == "related_to" for edge in graph["edges"])
