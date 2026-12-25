"""Intelligence graph endpoint. Every edge returned has evidence pointing at its source."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..graph import build_graph
from ..models import Document, IntelEvent, User
from .auth import get_current_user

router = APIRouter(prefix="/api/graph", tags=["graph"])

MAX_ITEMS = 200  # newest documents and events only, to keep the graph readable
DISCLAIMER = (
    "Relationships are built from pattern matches in stored documents and events. "
    "Each edge lists the evidence it came from. Check the source before relying on it."
)


class GraphNodeOut(BaseModel):
    id: str
    label: str
    type: str
    is_demo: bool


class GraphEvidenceOut(BaseModel):
    kind: str
    ref: str
    excerpt: str


class GraphEdgeOut(BaseModel):
    id: str
    source: str
    target: str
    relation: str
    evidence: list[GraphEvidenceOut]


class GraphOut(BaseModel):
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]
    counts: dict[str, int]
    disclaimer: str = DISCLAIMER


@router.get("", response_model=GraphOut)
def get_graph(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> GraphOut:
    docs = (
        db.query(Document)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .limit(MAX_ITEMS)
        .all()
    )
    events = (
        db.query(IntelEvent)
        .order_by(IntelEvent.occurred_at.desc(), IntelEvent.id.desc())
        .limit(MAX_ITEMS)
        .all()
    )
    graph = build_graph(
        documents=[{"id": d.id, "title": d.title, "content": d.content} for d in docs],
        events=[
            {
                "id": e.id,
                "title": e.title,
                "source_name": e.source_name,
                "category": e.category,
                "latitude": e.latitude,
                "longitude": e.longitude,
                "is_demo": e.is_demo,
            }
            for e in events
        ],
    )
    counts: dict[str, int] = {}
    for node in graph["nodes"]:
        counts[node["type"]] = counts.get(node["type"], 0) + 1
    return GraphOut(
        nodes=[GraphNodeOut(**n) for n in graph["nodes"]],
        edges=[
            GraphEdgeOut(
                id=e["id"],
                source=e["source"],
                target=e["target"],
                relation=e["relation"],
                evidence=[GraphEvidenceOut(**ev) for ev in e["evidence"]],
            )
            for e in graph["edges"]
        ],
        counts=counts,
    )
