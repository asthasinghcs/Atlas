from sqlalchemy.orm import Session

from reporting.graph_cache import build_graph_cache
from schemas.knowledge_graph import GraphEdge, GraphNode, KnowledgeGraph

MAX_CONNECTIONS = 5


def build_knowledge_graph(db: Session, limit: int = 100) -> KnowledgeGraph:
    cache = build_graph_cache(db)
    entities = cache["entity_by_id"]
    mentions = cache["mentions_per_entity"]
    adjacency = cache["adjacency"]
    ranked_ids = sorted(
        entities, key=lambda entity_id: (-mentions[entity_id], entities[entity_id].name, entity_id)
    )[:limit]
    selected = set(ranked_ids)
    nodes = [
        GraphNode(
            id=str(entity_id),
            label=entities[entity_id].name,
            type=entities[entity_id].entity_type.lower(),
            frequency=mentions[entity_id],
        )
        for entity_id in ranked_ids
    ]
    candidates = sorted(
        (-count, source, target)
        for source in ranked_ids
        for target, count in adjacency[source].items()
        if target in selected and source < target
    )
    degree = dict.fromkeys(ranked_ids, 0)
    edges = []
    for negative_weight, source, target in candidates:
        if degree[source] == MAX_CONNECTIONS or degree[target] == MAX_CONNECTIONS:
            continue

        edges.append(
            GraphEdge(
                source=str(source), target=str(target),
                relation="co_occurs_with", weight=-negative_weight,
            )
        )
        degree[source] += 1
        degree[target] += 1

    return KnowledgeGraph(nodes=nodes, edges=edges)
