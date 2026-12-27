"""API request and response contracts."""
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field, field_validator

class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    context: Optional[Dict[str, Any]] = None

    @field_validator("query", mode="before")
    @classmethod
    def strip_query(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class QueryResponse(BaseModel):
    answer: str
    results: Optional[List[Dict[str, Any]]] = None
    changes: Optional[List[Dict[str, Any]]] = None
    recommended_notifications: Optional[List[Dict[str, Any]]] = None
    reasoning: Optional[str] = None
    orchestration: Optional[Dict[str, Any]] = None
    conflicts_found: int = 0

class GraphStatsResponse(BaseModel):
    total_nodes: int
    total_edges: int
    people_count: int
    topics_count: int
    decisions_count: int
    density: float

class NodeInfo(BaseModel):
    id: str
    type: str
    label: str
    connections: int

class NodesResponse(BaseModel):
    nodes: List[NodeInfo]
    total_count: int


class EdgeInfo(BaseModel):
    source: str
    target: str
    edge_type: str
    weight: float


class EdgesResponse(BaseModel):
    edges: List[EdgeInfo]
    total_count: int

class PendingItem(BaseModel):
    message_id: str
    scope: str
    reason: str
    proposed_status: str | None
    quote: str | None


class GuardReplay(BaseModel):
    files: int
    states: dict[str, int]
    accepted_facts: int
    transitions: int
    replay_mutations: int


class ReviewQueue(BaseModel):
    enabled: bool
    items: list[PendingItem]
    total: int


class ReplayReviewQueue(ReviewQueue):
    mode: str
    replay: GuardReplay
