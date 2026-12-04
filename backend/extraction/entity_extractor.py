from functools import lru_cache

from extraction.entity_filters import is_valid_entity
from extraction.entity_normalizer import normalize_entity
from extraction.text_cleaner import clean_text
from extraction.entity_registry import lookup_entity
from extraction.entity_quality import is_high_quality_entity


@lru_cache(maxsize=1)
def load_model():
    import spacy

    return spacy.load("en_core_web_sm")


ENTITY_MAPPING = {
    "ORG": "Organization",
    "PERSON": "Person",
    "GPE": "Location",
    "LOC": "Location",
    "PRODUCT": "Product",
    "EVENT": "Event"
}


ALLOWED_LABELS = {
    "ORG",
    "GPE",
    "LOC",
    "PRODUCT"
}


INVALID_PHRASES = {
    "features",
    "feature",
    "review",
    "reviews",
    "pricing",
    "price",
    "pros",
    "cons",
    "plan",
    "plans",
    "guide",
    "article",
    "articles",
    "content",
    "click",
    "download",
    "login",
    "signup",
    "read more",
    "photo credit",
    "image credit",
    "advertisement",
    "copyright",
    "key features"
}


def extract_entities(
    text: str
):

    text = clean_text(
        text
    )

    doc = load_model()(text)

    entities = []

    seen = set()

    for ent in doc.ents:

        if ent.label_ not in ALLOWED_LABELS:
            continue

        entity_name = normalize_entity(
            ent.text.strip()
        )

        lower = entity_name.lower()

        if lower in INVALID_PHRASES:
            continue

        if entity_name.startswith("The "):
            continue

        if entity_name.startswith("A "):
            continue

        if entity_name.endswith("'s"):
            continue

        if ":" in entity_name:
            continue

        if "&" in entity_name:
            continue

        if "/" in entity_name:
            continue

        if len(
            entity_name.split()
        ) > 4:
            continue

        if not is_valid_entity(
            entity_name
        ):
            continue

        if not is_high_quality_entity(
            entity_name
        ):
            continue

        entity_type = ENTITY_MAPPING.get(
            ent.label_
        )

        if entity_type is None:
            continue

        entity = lookup_entity(
            entity_name,
            entity_type
        )

        entity_name = entity["name"]
        entity_type = entity["entity_type"]

        key = (
            entity_name.lower(),
            entity_type
        )

        if key in seen:
            continue

        seen.add(key)

        entities.append(
            {
                "name": entity_name,
                "entity_type": entity_type
            }
        )

    return entities
