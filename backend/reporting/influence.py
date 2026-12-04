from reporting.relationship_discovery import discover_relationships


def calculate_influence(
    entity_name: str,
    mentions: int,
    db
):

    relationships = discover_relationships(
        entity_name,
        db
    )

    total_strength = sum(
        relation["co_occurrences"]
        for relation in relationships
    )

    unique_connections = len(
        relationships
    )

    mention_score = min(
        mentions * 4,
        25
    )

    connection_score = min(
        unique_connections * 2,
        25
    )

    relationship_score = min(
        total_strength,
        30
    )

    diversity_bonus = 20

    if unique_connections < 10:

        diversity_bonus = unique_connections * 2

    influence_score = (
        mention_score
        + connection_score
        + relationship_score
        + diversity_bonus
    )

    influence_score = min(
        influence_score,
        100
    )

    confidence_score = (
        min(mentions * 3, 35)
        + min(unique_connections * 2, 30)
        + min(total_strength, 35)
    )

    confidence_score = min(
        confidence_score,
        100
    )

    if confidence_score >= 85:

        confidence = "Very High"

    elif confidence_score >= 70:

        confidence = "High"

    elif confidence_score >= 50:

        confidence = "Medium"

    else:

        confidence = "Low"

    return {

        "mentions": mentions,

        "unique_connections": unique_connections,

        "relationship_strength": total_strength,

        "influence_score": influence_score,

        "confidence_score": confidence_score,

        "confidence": confidence

    }