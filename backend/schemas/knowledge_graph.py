from pydantic import BaseModel


class GraphNode(BaseModel):
    id: str
    label: str
    type: str
    frequency: int


class GraphEdge(BaseModel):
    source: str
    target: str
    relation: str
    weight: float


class KnowledgeGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
