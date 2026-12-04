from datetime import date
import json
import os
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db.base import Base
from db.dependencies import get_db
from ingestion.edgar import import_industry
from ingestion.edgar_client import ARCHIVE, SUBMISSIONS, EdgarClient, EdgarError, annual_filing, filing_text
from main import app
from models import Document, EdgarFiling, ResearchRevision
from research.edgar_dependencies import ASML, INTEL, LAM, extract_dependency

FIXTURES = Path(__file__).with_name("fixtures") / "edgar"
USER_AGENT = "Atlas fixture tests fixture@example.test"
META = {
    ASML: ("0001628280-26-011378", "2026-02-25", "2025-12-31", "asml-20251231.htm"),
    INTEL: ("0000050863-26-000011", "2026-01-23", "2025-12-27", "intc-20251227.htm"),
    LAM: ("0000707549-25-000075", "2025-08-11", "2025-06-29", "lrcx-20250629.htm"),
}
EXPECTED = {
    "ASML": (
        "Carl Zeiss SMT",
        "Carl Zeiss SMT, our sole supplier of lenses, mirrors, illuminators, collectors and other critical optical components",
    ),
    "Intel": (
        "ASML",
        "ASML Holding N.V. (ASML) is currently the sole supplier of EUV lithography tools that we are deploying",
    ),
}


def submissions(issuer):
    accession, filed, period, filename = META[issuer]
    return {
        "cik": f"{issuer.cik:010d}",
        "filings": {
            "recent": {
                "form": [f"{issuer.annual_form}/A", issuer.annual_form, "8-K"],
                "accessionNumber": ["0000000000-26-000001", accession, "0000000000-25-000001"],
                "filingDate": ["2026-03-01", filed, "2025-07-01"],
                "reportDate": [period, period, "2025-07-01"],
                "primaryDocument": ["amendment.htm", filename, "notice.htm"],
            }
        },
    }


def responses():
    routes = {}
    for issuer, (accession, _, _, filename) in META.items():
        routes[f"{SUBMISSIONS}/CIK{issuer.cik:010d}.json"] = json.dumps(submissions(issuer)).encode()
        routes[f"{ARCHIVE}/{issuer.cik}/{accession.replace('-', '')}/{filename}"] = (
            FIXTURES / filename
        ).read_bytes()
    return routes


def transport(routes):
    session = MagicMock()

    def get(url, **kwargs):
        payload = routes[url]
        response = MagicMock()
        response.__enter__.return_value = response
        response.status_code = 200 if isinstance(payload, bytes) else payload
        response.iter_content.return_value = [payload] if isinstance(payload, bytes) else []
        return response

    session.get.side_effect = get
    return session


class EdgarTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine, autoflush=False)

        def database():
            with self.sessions() as db:
                yield db

        app.dependency_overrides[get_db] = database
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.http = TestClient(app, base_url="http://localhost")
        patcher = patch("ingestion.edgar_client.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_real_passages_and_companies_survive_import_and_api(self):
        session = transport(responses())
        client = EdgarClient(session, USER_AGENT)
        with self.sessions() as db:
            result = import_industry(db, client, 2025)
            self.assertEqual((result.filings, result.new_filings, result.dependencies, result.revision), (3, 3, 2, 1))
            count = db.scalar(select(func.count()).select_from(EdgarFiling))
        self.assertEqual(count, 3)
        self.assertEqual(len(session.get.call_args_list), 6)
        for call in session.get.call_args_list:
            self.assertEqual(call.kwargs["headers"]["User-Agent"], USER_AGENT)
            self.assertFalse(call.kwargs["allow_redirects"])
        response = self.http.get("/research/edgar-euv-2025")
        self.assertEqual(response.status_code, 200)
        case = response.json()
        self.assertEqual(case["origin"], "edgar")
        self.assertEqual(case["as_of"], "2026-02-25")
        self.assertEqual([item["company"] for item in case["paths"]], ["ASML", "Intel"])
        self.assertEqual({item["consumer"] for item in case["dependencies"]}, set(EXPECTED))
        for dependency in case["dependencies"]:
            consumer = dependency["consumer"]
            supplier, passage = EXPECTED[consumer]
            self.assertEqual(dependency["supplier"], supplier)
            self.assertEqual(dependency["status"], "source_reported")
            self.assertEqual(len(dependency["evidence"]), 1)
            item = dependency["evidence"][0]
            document = self.http.get(f"/documents/{item['document_id']}").json()
            self.assertEqual(item["publisher"], consumer)
            self.assertEqual(" ".join(item["excerpt"].split()), passage)
            self.assertEqual(document["content"][item["excerpt_start"]:item["excerpt_end"]], item["excerpt"])
            issuer = next(issuer for issuer in META if issuer.name == consumer)
            expected_filing = annual_filing(submissions(issuer), issuer, 2025)
            self.assertEqual(item["url"], expected_filing.url)
            self.assertIn(expected_filing.accession, item["locator"])
        with self.sessions() as db:
            lam = db.scalar(select(EdgarFiling).where(EdgarFiling.cik == LAM.cik))
            self.assertIn("single supplier", db.get(Document, lam.document_id).content)

    def test_repeat_uses_stored_filings_and_keeps_one_revision(self):
        client = EdgarClient(transport(responses()), USER_AGENT)
        with self.sessions() as db:
            import_industry(db, client, 2025)
            client.session.get.reset_mock()
            result = import_industry(db, client, 2025)
            self.assertEqual((result.new_filings, result.revision), (0, 1))
            self.assertEqual(client.session.get.call_count, 3)
            self.assertEqual(db.scalar(select(func.count()).select_from(Document)), 3)
            self.assertEqual(db.scalar(select(func.count()).select_from(ResearchRevision)), 1)

    def test_previously_imported_filing_can_gain_a_dependency_from_cached_text(self):
        client = EdgarClient(transport(responses()), USER_AGENT)
        with self.sessions() as db:
            with patch("ingestion.edgar.extract_dependency", side_effect=lambda issuer, text: (
                None if issuer == ASML else extract_dependency(issuer, text)
            )):
                first = import_industry(db, client, 2025)
            self.assertEqual((first.new_filings, first.dependencies, first.revision), (3, 1, 1))

            client.session.get.reset_mock()
            corrected = import_industry(db, client, 2025)
            self.assertEqual((corrected.new_filings, corrected.dependencies, corrected.revision), (0, 2, 2))
            self.assertEqual(client.session.get.call_count, 3)

        previous = self.http.get("/research/edgar-euv-2025", params={"version": 1}).json()
        latest = self.http.get("/research/edgar-euv-2025").json()
        self.assertEqual([item["consumer"] for item in previous["dependencies"]], ["Intel"])
        self.assertEqual([item["consumer"] for item in latest["dependencies"]], ["ASML", "Intel"])

    def test_evidence_offsets_can_point_deep_into_a_filing(self):
        routes = responses()
        filing = annual_filing(submissions(ASML), ASML, 2025)
        routes[filing.url] = routes[filing.url].replace(
            b"<h1>", b"<p>" + b"Example line of preceding filing text. " * 3000 + b"</p><h1>",
        )
        with self.sessions() as db:
            import_industry(db, EdgarClient(transport(routes), USER_AGENT), 2025)
        case = self.http.get("/research/edgar-euv-2025").json()
        item = case["dependencies"][0]["evidence"][0]
        self.assertGreater(item["excerpt_start"], 100_000)
        document = self.http.get(f"/documents/{item['document_id']}").json()
        self.assertEqual(document["content"][item["excerpt_start"]:item["excerpt_end"]], item["excerpt"])
        self.assertEqual(" ".join(item["excerpt"].split()), EXPECTED["ASML"][1])

    def test_failed_batch_keeps_no_partial_filings_or_case(self):
        routes = responses()
        filing = annual_filing(submissions(LAM), LAM, 2025)
        routes[filing.url] = 429
        with self.sessions() as db:
            with self.assertRaisesRegex(EdgarError, "HTTP 429"):
                import_industry(db, EdgarClient(transport(routes), USER_AGENT), 2025)
            self.assertEqual(db.scalar(select(func.count()).select_from(Document)), 0)
            self.assertEqual(db.scalar(select(func.count()).select_from(ResearchRevision)), 0)

    def test_all_unmatched_filings_are_stored_without_creating_a_case(self):
        routes = responses()
        for issuer in (ASML, INTEL):
            filing = annual_filing(submissions(issuer), issuer, 2025)
            routes[filing.url] = (
                f'<ix:nonNumeric name="dei:EntityCentralIndexKey">{issuer.cik}</ix:nonNumeric>'
                "<p>Our unnamed suppliers are important.</p>"
            ).encode()
        with self.sessions() as db:
            result = import_industry(db, EdgarClient(transport(routes), USER_AGENT), 2025)
            self.assertEqual((result.filings, result.dependencies, result.revision), (3, 0, None))
            self.assertEqual(db.scalar(select(func.count()).select_from(Document)), 3)
        self.assertEqual(self.http.get("/research/edgar-euv-2025").status_code, 404)

    def test_correct_original_annual_filing_for_the_report_year(self):
        result = annual_filing(submissions(INTEL), INTEL, 2025)
        self.assertEqual(result.accession, META[INTEL][0])
        self.assertEqual(result.period, date(2025, 12, 27))
        self.assertEqual(result.filed, date(2026, 1, 23))
        with self.assertRaisesRegex(EdgarError, "No 10-K"):
            annual_filing(submissions(INTEL), INTEL, 2024)

    def test_mismatched_cik_or_path_is_rejected(self):
        with self.assertRaisesRegex(EdgarError, "wrong CIK"):
            annual_filing(submissions(ASML), INTEL, 2025)
        payload = submissions(ASML)
        payload["filings"]["recent"]["primaryDocument"][1] = "../external.htm"
        with self.assertRaisesRegex(EdgarError, "invalid document reference"):
            annual_filing(payload, ASML, 2025)
        with self.assertRaisesRegex(EdgarError, "does not identify CIK"):
            filing_text((FIXTURES / META[ASML][3]).read_bytes(), expected_cik=INTEL.cik)

    def test_parses_visible_text_without_joining_paragraphs_or_xbrl_facts(self):
        text = filing_text(
            b'<ix:header><ix:nonNumeric name="dei:EntityCentralIndexKey">937966</ix:nonNumeric>'
            b'<ix:nonNumeric name="other">Hidden words</ix:nonNumeric></ix:header>'
            b'<p><span>First,</span>&nbsp;a paragraph.</p><p>Next line.</p>',
            expected_cik=ASML.cik,
        )
        self.assertEqual(text, "First, a paragraph.\nNext line.")

    def test_withholds_mentions_forecasts_and_lookalike_suppliers(self):
        _, passage = EXPECTED["Intel"]
        for text in (
            "Intel and ASML attended the conference.",
            f"It is not true that {passage}.",
            f"It is not true that\n{passage}.",
            f"If {passage}, this assumption needs testing.",
            f"Ex-{passage}.",
            passage.replace("sole supplier", "one of many suppliers"),
            passage.replace("we are deploying", "customers may deploy"),
            passage.replace("EUV lithography tools", "optical lenses"),
        ):
            with self.subTest(text=text):
                self.assertIsNone(extract_dependency(INTEL, text))
        self.assertIsNone(extract_dependency(LAM, passage))
        self.assertIsNone(extract_dependency(ASML, passage))

    def test_transport_rejects_redirects_and_oversize(self):
        url = f"{SUBMISSIONS}/CIK{ASML.cik:010d}.json"
        with self.assertRaisesRegex(EdgarError, "HTTP 302"):
            EdgarClient(transport({url: 302}), USER_AGENT).get(url, limit=10)
        with self.assertRaisesRegex(EdgarError, "size limit"):
            EdgarClient(transport({url: b"123"}), USER_AGENT).get(url, limit=2)

    def test_requires_a_declared_contact_before_making_requests(self):
        session = transport({})
        for value in ("", "Atlas (+https://example.test)", "name@example.test", "Atlas\n name@example.test"):
            with self.subTest(value=value), self.assertRaisesRegex(EdgarError, "contact email"):
                EdgarClient(session, value)
        session.get.assert_not_called()

    def test_rejected_access_is_reported_as_a_declaration_or_access_issue(self):
        url = f"{SUBMISSIONS}/CIK{ASML.cik:010d}.json"
        session = transport({url: 403})
        with self.assertRaisesRegex(EdgarError, "HTTP 403.*declared contact"):
            EdgarClient(session, USER_AGENT).get(url, limit=10)
        session.get.assert_called_once()

    def test_never_sends_operator_contact_to_non_sec_hosts(self):
        session = transport({})
        client = EdgarClient(session, USER_AGENT)
        for url in ("https://sec.gov.example.test/", "http://www.sec.gov/", "https://www.sec.gov@example.test/"):
            with self.subTest(url=url), self.assertRaisesRegex(EdgarError, "official SEC HTTPS host"):
                client.get(url, limit=10)
        session.get.assert_not_called()


@unittest.skipUnless(os.getenv("ATLAS_TEST_POSTGRES_URL"), "PostgreSQL integration URL not configured")
class PostgreSQLEdgarTest(unittest.TestCase):
    def test_filing_import_persists_against_migrated_tables(self):
        url = os.environ["ATLAS_TEST_POSTGRES_URL"]
        schema = f"atlas_edgar_test_{uuid4().hex}"
        admin = create_engine(url)
        self.addCleanup(admin.dispose)
        with admin.begin() as connection:
            connection.execute(text(f"CREATE SCHEMA {schema}"))
        try:
            engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
            try:
                config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
                with patch("db.database.engine", engine):
                    command.upgrade(config, "head")
                with sessionmaker(bind=engine)() as db, patch("ingestion.edgar_client.sleep"):
                    result = import_industry(db, EdgarClient(transport(responses()), USER_AGENT), 2025)
                    self.assertEqual((result.new_filings, result.dependencies), (3, 2))
                with sessionmaker(bind=engine)() as db:
                    self.assertEqual(db.scalar(select(func.count()).select_from(EdgarFiling)), 3)
                    self.assertEqual(db.scalar(select(ResearchRevision.origin)), "edgar")
            finally:
                engine.dispose()
        finally:
            with admin.begin() as connection:
                connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
