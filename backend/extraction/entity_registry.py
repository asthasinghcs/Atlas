import re


ENTITY_REGISTRY = {

    "AI": {
        "name": "Artificial Intelligence",
        "entity_type": "Technology"
    },

    "GOOGLE": {
        "name": "Google",
        "entity_type": "Organization"
    },

    "OPENAI": {
        "name": "OpenAI",
        "entity_type": "Organization"
    },

    "MICROSOFT": {
        "name": "Microsoft",
        "entity_type": "Organization"
    },

    "AMAZON": {
        "name": "Amazon",
        "entity_type": "Organization"
    },

    "AWS": {
        "name": "AWS",
        "entity_type": "Cloud Platform"
    },

    "NVIDIA": {
        "name": "NVIDIA",
        "entity_type": "Organization"
    },

    "APPLE": {
        "name": "Apple",
        "entity_type": "Organization"
    },

    "META": {
        "name": "Meta",
        "entity_type": "Organization"
    },

    "ANTHROPIC": {
        "name": "Anthropic",
        "entity_type": "Organization"
    }
}


NORMALIZATION_MAP = {

    "A.I.": "AI",
    "A.I": "AI",
    "AI": "AI",
    "Ai": "AI",
    "ai": "AI",

    "Artificial Intelligence": "AI",
    "artificial intelligence": "AI",

    "Google LLC": "GOOGLE",
    "Google Inc.": "GOOGLE",
    "Alphabet": "GOOGLE",
    "Alphabet Inc.": "GOOGLE",

    "Open AI": "OPENAI",

    "Microsoft Corporation": "MICROSOFT",

    "Amazon Inc.": "AMAZON",
    "Amazon.com": "AMAZON",

    "Amazon Web Services": "AWS",

    "Nvidia": "NVIDIA",
    "NVIDIA Corporation": "NVIDIA",

    "Meta Platforms": "META",
    "Facebook": "META",
    "Facebook Inc.": "META"
}


def normalize_lookup_key(
    entity_name: str
):

    entity_name = entity_name.strip()

    entity_name = re.sub(
        r"\s+",
        " ",
        entity_name
    )

    entity_name = NORMALIZATION_MAP.get(
        entity_name,
        entity_name
    )

    return entity_name.upper()


def lookup_entity(
    entity_name: str,
    detected_type: str
):

    key = normalize_lookup_key(
        entity_name
    )

    if key in ENTITY_REGISTRY:

        return ENTITY_REGISTRY[key]

    return {
        "name": entity_name,
        "entity_type": detected_type
    }