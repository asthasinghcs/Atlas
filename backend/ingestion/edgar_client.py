from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
import json
import re
from time import monotonic, sleep
from urllib.parse import urlsplit

import requests

SUBMISSIONS = "https://data.sec.gov/submissions"
ARCHIVE = "https://www.sec.gov/Archives/edgar/data"
SEC_HOSTS = frozenset({"data.sec.gov", "www.sec.gov"})
MAX_TEXT_CHARS = 4_000_000
MAX_FILING_BYTES = 32 * 1024 * 1024
MAX_SUBMISSIONS_BYTES = 4 * 1024 * 1024
ACCESSION = re.compile(r"[0-9]{10}-[0-9]{2}-[0-9]{6}")
PRIMARY_DOCUMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.html?", re.IGNORECASE)
CONTACT_EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,63}")


class EdgarError(ValueError):
    pass


@dataclass(frozen=True)
class Issuer:
    cik: int
    name: str
    annual_form: str


@dataclass(frozen=True)
class Filing:
    issuer: Issuer
    accession: str
    filed: date
    period: date
    primary_document: str

    @property
    def url(self) -> str:
        return f"{ARCHIVE}/{self.issuer.cik}/{self.accession.replace('-', '')}/{self.primary_document}"


def annual_filing(payload: dict, issuer: Issuer, year: int) -> Filing:
    try:
        if int(payload["cik"]) != issuer.cik:
            raise EdgarError(f"EDGAR returned the wrong CIK for {issuer.name}")
        recent = payload["filings"]["recent"]
        keys = ("form", "accessionNumber", "filingDate", "reportDate", "primaryDocument")
        candidates = []
        for form, accession, filed_at, period_end, document in zip(
            *(recent[key] for key in keys), strict=True
        ):
            if form != issuer.annual_form or not period_end:
                continue
            period = date.fromisoformat(period_end)
            if period.year != year:
                continue
            if not ACCESSION.fullmatch(accession) or not PRIMARY_DOCUMENT.fullmatch(document):
                raise EdgarError(f"EDGAR returned an invalid document reference for {issuer.name}")
            filed = date.fromisoformat(filed_at)
            if filed < period:
                raise EdgarError(f"EDGAR filing date precedes the fiscal period for {issuer.name}")
            candidates.append(Filing(issuer, accession, filed, period, document))
    except EdgarError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise EdgarError(f"Invalid EDGAR submissions response for {issuer.name}") from error

    if not candidates:
        raise EdgarError(f"No {issuer.annual_form} for {issuer.name} ending in {year} in recent submissions")
    return max(candidates, key=lambda filing: (filing.period, filing.filed, filing.accession))


class EdgarClient:
    def __init__(self, session: requests.Session, user_agent: str):
        app_name, _, email = user_agent.strip().rpartition(" ")
        if not app_name.strip() or not CONTACT_EMAIL.fullmatch(email) or not user_agent.isascii() or any(
            ord(character) < 32 or ord(character) == 127 for character in user_agent
        ):
            raise EdgarError("Set ATLAS_SEC_USER_AGENT to your application name followed by a contact email")
        self.session = session
        self.user_agent = f"{app_name.strip()} {email}"
        self.next_request_at = 0.0

    def get(self, url: str, limit: int) -> bytes:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc not in SEC_HOSTS:
            raise EdgarError("EDGAR requests require an official SEC HTTPS host")
        sleep(max(0, self.next_request_at - monotonic()))
        self.next_request_at = monotonic() + 0.5
        deadline = monotonic() + 60
        with self.session.get(
            url, headers={"User-Agent": self.user_agent}, timeout=(5, 15),
            allow_redirects=False, stream=True,
        ) as response:
            if response.status_code == 403:
                raise EdgarError(
                    f"EDGAR returned HTTP 403 for {url}. "
                    "Confirm the declared contact and check SEC fair-access guidance before retrying."
                )
            if response.status_code != 200:
                raise EdgarError(f"EDGAR returned HTTP {response.status_code} for {url}")
            body = bytearray()
            for chunk in response.iter_content(chunk_size=65_536):
                if monotonic() > deadline:
                    raise EdgarError(f"EDGAR download exceeded its time limit for {url}")
                if len(body) + len(chunk) > limit:
                    raise EdgarError(f"EDGAR response exceeds its size limit for {url}")
                body.extend(chunk)
        return bytes(body)

    def discover(self, issuer: Issuer, year: int) -> Filing:
        raw = self.get(f"{SUBMISSIONS}/CIK{issuer.cik:010d}.json", MAX_SUBMISSIONS_BYTES)
        try:
            payload = json.loads(raw)
        except (UnicodeError, ValueError) as error:
            raise EdgarError(f"Invalid EDGAR submissions JSON for {issuer.name}") from error
        return annual_filing(payload, issuer, year)

    def download(self, filing: Filing) -> str:
        raw = self.get(filing.url, MAX_FILING_BYTES)
        return filing_text(raw, expected_cik=filing.issuer.cik)


_BLOCKS = frozenset({
    "address", "article", "blockquote", "br", "dd", "div", "dl", "dt", "footer",
    "h1", "h2", "h3", "h4", "h5", "h6", "header", "li", "main", "ol", "p",
    "section", "table", "tbody", "td", "th", "tr", "ul",
})
_HIDDEN = frozenset({"head", "script", "style", "noscript", "svg", "ix:header", "ix:hidden"})
_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input",
                   "link", "meta", "param", "source", "track", "wbr"})
_HIDDEN_STYLE = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b", re.I)


class FilingTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden_stack = []
        self.parts = []
        self.ciks = set()
        self.cik_value = None

    def handle_starttag(self, tag, attrs):
        if tag not in _VOID:
            properties = dict(attrs)
            if tag == "ix:nonnumeric" and (properties.get("name") or "").lower() == "dei:entitycentralindexkey":
                self.cik_value = []
            if (
                self.hidden_stack or tag in _HIDDEN or "hidden" in properties
                or _HIDDEN_STYLE.search(properties.get("style") or "")
            ):
                self.hidden_stack.append(tag)
                return
        if not self.hidden_stack and tag in _BLOCKS:
            self.parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "ix:nonnumeric" and self.cik_value is not None:
            value = "".join(self.cik_value).strip()
            if re.fullmatch(r"[0-9]{1,10}", value):
                self.ciks.add(int(value))
            self.cik_value = None
        if self.hidden_stack:
            if tag in self.hidden_stack:
                while self.hidden_stack.pop() != tag:
                    pass
            return
        if tag in _BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.cik_value is not None:
            self.cik_value.append(data)
        if not self.hidden_stack:
            self.parts.append(re.sub(r"\s+", " ", data))


def filing_text(raw: bytes, *, expected_cik: int) -> str:
    parser = FilingTextParser()
    parser.feed(raw.decode("utf-8-sig", errors="strict"))
    parser.close()
    if parser.ciks != {expected_cik}:
        raise EdgarError(f"Primary filing does not identify CIK {expected_cik:010d}")
    paragraphs = (" ".join(line.split()) for line in "".join(parser.parts).split("\n"))
    text = "\n".join(paragraph for paragraph in paragraphs if paragraph)
    if not text or "\x00" in text:
        raise EdgarError("EDGAR filing contains no usable visible text")
    if len(text) > MAX_TEXT_CHARS:
        raise EdgarError("Normalized EDGAR filing exceeds its text limit")
    return text
