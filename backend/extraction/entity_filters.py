import re


MIN_LENGTH = 2
MAX_LENGTH = 60


INVALID_ENTITIES = {

    "premium",
    "run",
    "overall",
    "reviews",
    "review",
    "guarantees",
    "pros",
    "cons",
    "pricing",
    "price",
    "plan",
    "plans",
    "premium plan",
    "free plan",
    "unlimited plan",
    "team plan",
    "position tracking",
    "white label",
    "personalize",
    "send",
    "finds",
    "limited",
    "program",
    "content",
    "screen",
    "need",
    "magic",
    "note",
    "notes",
    "offer",
    "offers",
    "feature",
    "features",
    "tool",
    "tools",
    "guide",
    "tips",
    "update",
    "updates",
    "version",
    "versions",
    "website",
    "page",
    "pages",
    "post",
    "posts",
    "image",
    "images",
    "video",
    "videos",
    "article",
    "articles",
    "file",
    "files",
    "click",
    "download",
    "login",
    "signup",
    "account",
    "photo credit",
    "image credit",
    "advertisement",
    "read more",
    "copyright"
}


def is_valid_entity(
    entity_name: str
) -> bool:

    if not entity_name:
        return False

    entity_name = entity_name.strip()

    if len(entity_name) < MIN_LENGTH:
        return False

    if len(entity_name) > MAX_LENGTH:
        return False

    lower = entity_name.lower()

    if lower in INVALID_ENTITIES:
        return False

    if entity_name.isnumeric():
        return False

    if re.fullmatch(r"\d+[kKmMbB]?", entity_name):
        return False

    if re.search(r"https?://", entity_name):
        return False

    if re.search(r"www\.", entity_name):
        return False

    if "@" in entity_name:
        return False

    if "$" in entity_name or "₹" in entity_name or "€" in entity_name:
        return False

    if len(entity_name.split()) > 5:
        return False

    if entity_name.count(":") > 0:
        return False

    if entity_name.count("|") > 0:
        return False

    if entity_name.count("/") > 1:
        return False

    if re.search(r"[<>[\]{}]", entity_name):
        return False

    letters = sum(
        c.isalpha()
        for c in entity_name
    )

    if letters < 2:
        return False

    words = entity_name.split()

    lowercase_words = sum(
        word.islower()
        for word in words
    )

    if (
        len(words) >= 2
        and lowercase_words == len(words)
    ):
        return False

    return True