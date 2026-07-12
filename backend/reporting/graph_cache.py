from collections import Counter, defaultdict

from sqlalchemy.orm import Session

from models.entity import Entity
from models.document_entity import DocumentEntity


def build_graph_cache(db: Session):

    entities = db.query(Entity).all()

    links = db.query(DocumentEntity).all()

    entity_by_id = {}

    entity_name_by_id = {}

    entity_type_by_id = {}

    for entity in entities:

        entity_by_id[entity.id] = entity

        entity_name_by_id[entity.id] = entity.name

        entity_type_by_id[entity.id] = entity.entity_type

    mentions_per_entity = Counter()

    document_to_entities = defaultdict(list)

    for link in links:

        mentions_per_entity[link.entity_id] += 1

        document_to_entities[link.document_id].append(
            link.entity_id
        )

    adjacency = defaultdict(Counter)

    for entity_ids in document_to_entities.values():

        unique = list(set(entity_ids))

        for i in range(len(unique)):

            for j in range(i + 1, len(unique)):

                a = unique[i]

                b = unique[j]

                adjacency[a][b] += 1

                adjacency[b][a] += 1

    relationship_strength = {}

    for entity_id, neighbours in adjacency.items():

        relationship_strength[entity_id] = sum(
            neighbours.values()
        )

    return {

        "entity_by_id": entity_by_id,

        "entity_name_by_id": entity_name_by_id,

        "entity_type_by_id": entity_type_by_id,

        "mentions_per_entity": mentions_per_entity,

        "document_to_entities": document_to_entities,

        "adjacency": adjacency,

        "relationship_strength": relationship_strength

    }