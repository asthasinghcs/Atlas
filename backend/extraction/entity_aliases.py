ALIASES = {

    # ---------- Google ----------

    "Google LLC": "Google",
    "Google Inc.": "Google",
    "Alphabet": "Google",
    "Alphabet Inc.": "Google",
    "Alphabet LLC": "Google",

    # ---------- Microsoft ----------

    "Microsoft Corporation": "Microsoft",
    "Microsoft Corp": "Microsoft",

    # ---------- Apple ----------

    "Apple Inc.": "Apple",

    # ---------- Amazon ----------

    "Amazon.com": "Amazon",
    "Amazon.com Inc.": "Amazon",
    "Amazon Inc.": "Amazon",

    # ---------- AWS ----------

    "Amazon Web Services": "AWS",
    "Amazon Web Services Inc.": "AWS",

    # ---------- Meta ----------

    "Meta Platforms": "Meta",
    "Meta Platforms Inc.": "Meta",
    "Facebook Inc.": "Meta",
    "Facebook": "Meta",

    # ---------- NVIDIA ----------

    "NVIDIA Corporation": "NVIDIA",
    "Nvidia Corporation": "NVIDIA",
    "Nvidia": "NVIDIA",

    # ---------- AMD ----------

    "Advanced Micro Devices": "AMD",
    "Advanced Micro Devices Inc.": "AMD",

    # ---------- Intel ----------

    "Intel Corporation": "Intel",

    # ---------- TSMC ----------

    "Taiwan Semiconductor Manufacturing Company": "TSMC",

    # ---------- IBM ----------

    "International Business Machines": "IBM",

    # ---------- OpenAI ----------

    "Open AI": "OpenAI",
    "OpenAI Inc.": "OpenAI",
    "OpenAI LLC": "OpenAI",

    # ---------- Anthropic ----------

    "Anthropic PBC": "Anthropic",

    # ---------- Google AI ----------

    "Google DeepMind": "DeepMind",

    # ---------- Cloud ----------

    "Google Cloud Platform": "Google Cloud",

    "Microsoft Azure": "Azure",

    # ---------- Products ----------

    "Github Copilot": "GitHub Copilot",

    "Chat GPT": "ChatGPT",

    "Google Gemini": "Gemini",

    "Claude AI": "Claude",

}

def resolve_alias(
    entity_name: str
):

    return ALIASES.get(
        entity_name,
        entity_name
    )