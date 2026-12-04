from collections import Counter, defaultdict
from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from models.document_entity import DocumentEntity
from models.entity import Entity


def build_graph_cache(db: Session):
    entities = {entity.id: entity for entity in db.scalars(select(Entity))}
    document_to_entities = defaultdict(set)
    for document_id, entity_id in db.execute(
        select(DocumentEntity.document_id, DocumentEntity.entity_id)
    ):
        if entity_id in entities:
            document_to_entities[document_id].add(entity_id)

    mentions = Counter()
    adjacency = defaultdict(Counter)
    for entity_ids in document_to_entities.values():
        mentions.update(entity_ids)
        for a, b in combinations(entity_ids, 2):
            adjacency[a][b] += 1
            adjacency[b][a] += 1

    return {
        "entity_by_id": entities,
        "entity_name_by_id": {key: entity.name for key, entity in entities.items()},
        "entity_type_by_id": {key: entity.entity_type for key, entity in entities.items()},
        "mentions_per_entity": mentions,
        "document_to_entities": document_to_entities,
        "adjacency": adjacency,
        "relationship_strength": {
            key: sum(neighbours.values()) for key, neighbours in adjacency.items()
        },
    }
