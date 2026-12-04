import re


REMOVE_PATTERNS = [

    r"Photo Credit.*",

    r"Image Credit.*",

    r"Read More.*",

    r"Click Here.*",

    r"Subscribe.*",

    r"Advertisement",

    r"ADVERTISEMENT",

    r"\$\d+(?:\.\d+)?(?:\/month|\/year)?",

    r"\bPros\b",

    r"\bCons\b",

    r"\bPricing\b",

    r"\bFeatures\b",

    r"\bUnlimited Plan\b",

    r"http\S+",

    r"www\.\S+",

]


def clean_text(
    text: str
):

    cleaned = text

    for pattern in REMOVE_PATTERNS:

        cleaned = re.sub(
            pattern,
            " ",
            cleaned,
            flags=re.IGNORECASE
        )

    cleaned = re.sub(
        r"\s+",
        " ",
        cleaned
    )

    return cleaned.strip()