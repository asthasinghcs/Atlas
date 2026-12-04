from sqlalchemy.orm import Session

from reporting.graph_cache import build_graph_cache


def build_entity_intelligence(
    db: Session
):

    cache = build_graph_cache(db)

    entity_name_by_id = cache["entity_name_by_id"]
    entity_type_by_id = cache["entity_type_by_id"]
    mentions_per_entity = cache["mentions_per_entity"]
    adjacency = cache["adjacency"]
    relationship_strength = cache["relationship_strength"]

    rankings = []

    for entity_id, entity_name in entity_name_by_id.items():

        mentions = mentions_per_entity.get(entity_id, 0)

        neighbours = adjacency.get(entity_id, {})

        unique_connections = len(neighbours)

        total_strength = relationship_strength.get(entity_id, 0)

        mention_score = min(mentions * 4, 25)

        connection_score = min(unique_connections * 2, 25)

        relationship_score = min(total_strength, 30)

        diversity_bonus = min(unique_connections * 2, 20)

        influence_score = min(
            mention_score
            + connection_score
            + relationship_score
            + diversity_bonus,
            100
        )

        top_connections = []

        for other_id, count in sorted(
            neighbours.items(),
            key=lambda x: x[1],
            reverse=True
        )[:10]:

            top_connections.append(
                {
                    "name": entity_name_by_id[other_id],
                    "co_occurrences": count,
                }
            )

        rankings.append(
            {
                "id": entity_id,
                "entity": entity_name,
                "entity_type": entity_type_by_id[entity_id],
                "mentions": mentions,
                "relationship_strength": total_strength,
                "unique_connections": unique_connections,
                "influence_score": influence_score,
                "top_connections": top_connections,
            }
        )

    rankings.sort(
        key=lambda x: (
            x["influence_score"],
            x["mentions"],
        ),
        reverse=True,
    )

    return rankings
