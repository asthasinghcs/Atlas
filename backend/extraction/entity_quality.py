import re


COMMON_WORDS = {

    "feature",
    "features",
    "review",
    "reviews",
    "pricing",
    "price",
    "plan",
    "plans",
    "guide",
    "tutorial",
    "tips",
    "article",
    "articles",
    "content",
    "optimization",
    "checker",
    "grammar",
    "punctuation",
    "premium",
    "unlimited",
    "pros",
    "cons",
    "click",
    "download",
    "login",
    "signup",
    "read",
    "more",
    "image",
    "photo",
    "copyright",
    "digital",
    "technology",
    "solution",
    "service",
    "platform",
    "website",
    "application",
    "software",
    "tool",
    "tools",
    "system",
    "product"

}


STOP_ENTITIES = {

    "seo",
    "api",
    "json",
    "html",
    "css",
    "cms",
    "faq",
    "ppc",
    "aio",
    "ai mode",
    "first answer",
    "unfortunately",
    "read more",
    "click here",
    "latest news",
    "breaking news"

}


def is_high_quality_entity(
    entity_name: str
):

    if not entity_name:
        return False

    entity_name = entity_name.strip()

    lower = entity_name.lower()

    if lower in STOP_ENTITIES:
        return False

    if len(entity_name) < 3:
        return False

    if len(entity_name) > 60:
        return False

    words = entity_name.split()

    if len(words) > 4:
        return False

    if entity_name.endswith("'s"):
        return False

    if ":" in entity_name:
        return False

    if "/" in entity_name:
        return False

    if "\\" in entity_name:
        return False

    if "&" in entity_name:
        return False

    if "#" in entity_name:
        return False

    if "@" in entity_name:
        return False

    if re.search(r"\d", entity_name):
        return False

    if re.fullmatch(r"[A-Z]{1,2}", entity_name):
        return False

    if re.fullmatch(r"[a-z]+", entity_name):
        return False

    lower_words = [
        word.lower()
        for word in words
    ]

    if any(
        word in COMMON_WORDS
        for word in lower_words
    ):
        return False

    capitals = sum(
        word[0].isupper()
        for word in words
        if word
    )

    if capitals == 0:
        return False

    if capitals < len(words):
        return False

    return True