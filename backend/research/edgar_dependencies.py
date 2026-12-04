from dataclasses import dataclass
import re

from ingestion.edgar_client import Issuer

ASML = Issuer(937966, "ASML", "20-F")
INTEL = Issuer(50863, "Intel", "10-K")
LAM = Issuer(707549, "Lam Research", "10-K")
AMD = Issuer(2488, "AMD", "10-K")
NVIDIA = Issuer(1045810, "NVIDIA", "10-K")
TSMC = Issuer(1046179, "TSMC", "20-F")

OPTICS_SUPPLIER = "Carl Zeiss SMT"
EUV_CHANNEL = "euv-lithography"
FOUNDRY_CHANNEL = "wafer-foundry"


@dataclass(frozen=True)
class DisclosureRule:
    suppliers: tuple[str, ...]
    scope: str
    channel: str
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class ReportedDependency:
    consumer: str
    supplier: str
    scope: str
    channel: str
    start: int
    end: int
    line: int


def disclosure_pattern(pattern: str) -> re.Pattern[str]:
    # SEC HTML may put each visual line in a separate block.
    return re.compile(r"(?<![\w-])(?:" + pattern.replace(" ", r"[ \n]+") + r")(?![\w-])", re.IGNORECASE)


# Each rule expects a first-party disclosure from a specific filer and
# requires a named supplier, an affirmative role, and a compatible product.
_RULES = {
    ASML: (
        DisclosureRule(
            (OPTICS_SUPPLIER,), "Critical lithography optics", EUV_CHANNEL,
            disclosure_pattern(
                r"Carl Zeiss SMT(?: GmbH)?(?:"
                r", our sole supplier of lenses, mirrors, illuminators, collectors and other critical optical components"
                r"| is our single supplier, and we are their single customer, of optical columns for lithography systems"
                r")"
            ),
        ),
    ),
    INTEL: (
        DisclosureRule(
            (ASML.name,), "EUV lithography tools", EUV_CHANNEL,
            disclosure_pattern(
                r"ASML(?: Holding N\.V\. \(ASML\))? is (?:currently )?the sole supplier "
                r"of EUV lithography tools that we are deploying"
            ),
        ),
    ),
    AMD: (
        DisclosureRule(
            (TSMC.name,), "All microprocessor and GPU wafers at 7 nm or smaller", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We rely on (?:Taiwan Semiconductor Manufacturing Company Limited \(TSMC\)|TSMC) "
                r"for (?:the production of )?all wafers for microprocessor and GPU products at "
                r"7 (?:nanometer \(nm\)|nm) or smaller nodes"
            ),
        ),
        DisclosureRule(
            ("GlobalFoundries",), "Primary source for microprocessor and GPU wafers above 7 nm", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"we rely primarily on GLOBALFOUNDRIES(?: Inc\.)?(?: \(GF\))? "
                r"for wafers for microprocessor and GPU products (?:manufactured )?at "
                r"(?:process )?nodes (?:larger than|above) 7 nm"
            ),
        ),
    ),
    NVIDIA: (
        DisclosureRule(
            (TSMC.name, "Samsung Electronics"), "Semiconductor wafers (one of multiple named foundries)",
            FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We utilize foundries, such as (?:Taiwan Semiconductor Manufacturing Company Limited, or )?TSMC,? "
                r"and (?:Samsung Electronics Co\., Ltd\., or )?Samsung(?: Electronics)?,? "
                r"to produce our semiconductor wafers"
            ),
        ),
    ),
}

_SENTENCE_START = re.compile(r"[.!?](?:\s|$)")
_UNCERTAIN = re.compile(
    r"\b(?:if|could|would|might|may|whether|formerly|not|never|no longer|incorrect|untrue)\b",
    re.IGNORECASE,
)
_OTHER_RECIPIENT = re.compile(r"\s+(?:only|elsewhere)?\s*for (?:another|other)\b", re.IGNORECASE)


def extract_dependencies(issuer: Issuer, content: str) -> list[ReportedDependency]:
    dependencies = []
    for rule in _RULES.get(issuer, ()):
        for match in rule.pattern.finditer(content):
            previous = content[max(0, match.start() - 700):match.start()]
            prefix = _SENTENCE_START.split(previous)[-1]
            suffix = content[match.end():match.end() + 40]
            if _UNCERTAIN.search(prefix) or _OTHER_RECIPIENT.match(suffix):
                continue

            line = 1 + content.count("\n", 0, match.start())
            dependencies.extend(
                ReportedDependency(
                    issuer.name, supplier, rule.scope, rule.channel, match.start(), match.end(), line,
                )
                for supplier in rule.suppliers
            )
            break
    return dependencies
