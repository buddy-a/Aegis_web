"""Intelligence graph: relationships between documents, entities, events, organisations and locations.

Rule: every edge carries at least one evidence item that points at the document or event it came from.
An edge without evidence is never created.

The graph is computed on the fly from stored documents and events. Nothing is stored twice.
"""
from .analysis import extract_entities

EXCERPT_MAX = 200
MAX_DOCS_PER_ENTITY_PAIRING = 20  # keeps the shares_entity pairs from exploding


def _ev(kind: str, ref: str, excerpt: str) -> dict:
    return {"kind": kind, "ref": ref, "excerpt": excerpt[:EXCERPT_MAX]}


def build_graph(documents: list[dict], events: list[dict]) -> dict:
    """documents: id, title, content. events: id, title, source_name, category,
    latitude, longitude, is_demo. Returns nodes and edges as plain dicts."""
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}

    def add_node(node_id: str, label: str, node_type: str, is_demo: bool = False) -> None:
        nodes.setdefault(node_id, {
            "id": node_id, "label": label, "type": node_type, "is_demo": is_demo,
        })

    def add_edge(source: str, target: str, relation: str, evidence: list[dict]) -> None:
        edge_id = f"{source}|{relation}|{target}"
        if edge_id not in edges:
            edges[edge_id] = {
                "id": edge_id, "source": source, "target": target,
                "relation": relation, "evidence": [],
            }
        seen = {(e["ref"], e["excerpt"]) for e in edges[edge_id]["evidence"]}
        for item in evidence:
            if (item["ref"], item["excerpt"]) not in seen:
                edges[edge_id]["evidence"].append(item)
                seen.add((item["ref"], item["excerpt"]))

    # Documents mention entities. Remember which documents mention each entity.
    mentions: dict[str, list[tuple[str, str]]] = {}
    for doc in documents:
        doc_node = f"document:{doc['id']}"
        add_node(doc_node, doc["title"], "document")
        found = extract_entities(doc["content"])
        for kind, values in (
            ("email", found["emails"]),
            ("url", found["urls"]),
            ("ip", found["ip_addresses"]),
        ):
            for value in values:
                entity_node = f"entity:{kind}:{value}"
                add_node(entity_node, value, "entity")
                ref = doc_node
                add_edge(doc_node, entity_node, "mentions", [_ev("document", ref, value)])
                mentions.setdefault(entity_node, []).append((doc_node, value))

    # Two documents that mention the same entity are related through it.
    for entity_node, docs in mentions.items():
        docs = sorted(docs)[:MAX_DOCS_PER_ENTITY_PAIRING]
        for i in range(len(docs)):
            for j in range(i + 1, len(docs)):
                (a, value), (b, _) = docs[i], docs[j]
                add_edge(a, b, "shares_entity", [
                    _ev("document", a, value),
                    _ev("document", b, value),
                ])

    # Events: who reported them, and where they happened (when coordinates exist).
    for ev in events:
        event_node = f"event:{ev['id']}"
        add_node(event_node, ev["title"], "event", ev["is_demo"])

        org_node = f"organisation:{ev['source_name']}"
        add_node(org_node, ev["source_name"], "organisation", ev["is_demo"])
        add_edge(event_node, org_node, "reported_by", [_ev("event", event_node, ev["title"])])

        if ev["latitude"] is not None and ev["longitude"] is not None:
            lat, lon = round(ev["latitude"], 1), round(ev["longitude"], 1)
            loc_node = f"location:{lat},{lon}"
            add_node(loc_node, f"{lat}, {lon}", "location", ev["is_demo"])
            add_edge(event_node, loc_node, "located_at", [
                _ev("event", event_node, f"{ev['latitude']}, {ev['longitude']}"),
            ])

    return {"nodes": list(nodes.values()), "edges": list(edges.values())}
