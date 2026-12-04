from dataclasses import dataclass
import re

from ingestion.edgar_client import Issuer

ASML = Issuer(937966, "ASML", "20-F")
INTEL = Issuer(50863, "Intel", "10-K")
LAM = Issuer(707549, "Lam Research", "10-K")
ISSUERS = (ASML, INTEL, LAM)
OPTICS_SUPPLIER = "Carl Zeiss SMT"
CHANNEL = "euv-lithography"


def disclosure_pattern(pattern: str) -> re.Pattern[str]:
    # SEC HTML may put each visual line in a separate block.
    return re.compile(pattern.replace(" ", r"[ \n]+"), re.IGNORECASE)


# Each rule expects a first-party disclosure from a specific filer and
# requires a named supplier, an affirmative role, and a compatible product.
_RULES = {
    ASML: (
        OPTICS_SUPPLIER,
        "Critical lithography optics",
        disclosure_pattern(
            r"(?<![\w-])Carl Zeiss SMT(?: GmbH)?(?:"
            r", our sole supplier of lenses, mirrors, illuminators, collectors and other critical optical components"
            r"| is our single supplier, and we are their single customer, of optical columns for lithography systems"
            r")(?![\w-])",
        ),
    ),
    INTEL: (
        ASML.name,
        "EUV lithography tools",
        disclosure_pattern(
            r"(?<![\w-])ASML(?: Holding N\.V\. \(ASML\))? is (?:currently )?the sole supplier "
            r"of EUV lithography tools that we are deploying(?![\w-])",
        ),
    ),
}
_SENTENCE_START = re.compile(r"[.!?](?:\s|$)")
_UNCERTAIN = re.compile(
    r"\b(?:if|could|would|might|may|whether|formerly|not|never|no longer|incorrect|untrue)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ReportedDependency:
    consumer: str
    supplier: str
    scope: str
    start: int
    end: int
    line: int


def extract_dependency(issuer: Issuer, content: str) -> ReportedDependency | None:
    rule = _RULES.get(issuer)
    if rule is None:
        return None
    supplier, scope, pattern = rule
    for match in pattern.finditer(content):
        previous = content[max(0, match.start() - 700):match.start()]
        prefix = _SENTENCE_START.split(previous)[-1]
        suffix = content[match.end():match.end() + 40]
        if _UNCERTAIN.search(prefix) or re.match(r"\s+(?:only|elsewhere)?\s*for (?:another|other)\b", suffix, re.I):
            continue
        return ReportedDependency(
            issuer.name, supplier, scope, match.start(), match.end(),
            1 + content.count("\n", 0, match.start()),
        )
    return None
