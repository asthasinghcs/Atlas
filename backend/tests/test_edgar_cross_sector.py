from hashlib import sha256
import os
import unittest

import requests
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from db.base import Base
from ingestion.edgar import _CROSS_SECTOR_PILOTS, _PILOTS, _V2_PILOTS, import_industry
from ingestion.edgar_client import EdgarClient
from models import Document, EdgarFiling
from research.edgar_dependencies import COKE_CONSOLIDATED, KINIKSA, SOUTHWEST, extract_dependencies
from research.discovery import discover
from research.read import read_case
from research.update_aircraft import BOEING_REPORT, PASSAGES, SOUTHWEST_REPORT, _follow_up, update_aircraft
from ingestion.edgar_client import EdgarError


EXPECTED = {
    "edgar-commercial-aircraft-2025": (
        "Southwest Airlines", "Boeing", "commercial-aircraft", "0000092380-26-000004",
        "23914f7531f1574eff486b77c40157f1bd623f5d1f718b96e785c90b38ed4df5",
    ),
    "edgar-beverages-2025": (
        "Coca-Cola Consolidated", "The Coca-Cola Company", "beverage-supply", "0001628280-26-009057",
        "0fb2ef8db7892d071db9dccc6d8cac7dc555373d3e3d8f697c54f853a6de6083",
    ),
    "edgar-biopharma-2025": (
        "Kiniksa Pharmaceuticals", "Regeneron Pharmaceuticals", "drug-substance", "0001104659-26-019168",
        "96421c9f3249b9d11b768a8807a735c92210c58d95330f14a08fb76faff39fed",
    ),
}


class CrossSectorRulesTest(unittest.TestCase):
    def test_aviation_follow_up_requires_a_unique_exact_passage(self):
        statement, _ = PASSAGES[BOEING_REPORT]
        content = f"Earlier context.\n{statement.replace(' at ', ' at\n')}\nOther information."
        source, evidence = _follow_up(BOEING_REPORT, content)
        self.assertEqual(" ".join(source.content[evidence.start:evidence.end].split()), statement)
        with self.assertRaisesRegex(EdgarError, "found 2"):
            _follow_up(BOEING_REPORT, f"{statement}\n{statement}")
        with self.assertRaisesRegex(EdgarError, "found 0"):
            _follow_up(BOEING_REPORT, "No reviewed passage.")

    def test_v2_keeps_the_company_cohort_fixed(self):
        self.assertEqual(
            [pilot.issuers for pilot in _V2_PILOTS],
            [pilot.issuers for pilot in _PILOTS + _CROSS_SECTOR_PILOTS],
        )

    def test_matches_only_supported_roles(self):
        disclosures = (
            (SOUTHWEST, "The Company is currently dependent on Boeing as the sole manufacturer of the Company's aircraft",
             "Boeing", "sole manufacturer"),
            (COKE_CONSOLIDATED,
             "Approximately 85% of the Company's total bottle/can sales volume to retail customers consists of products "
             "of The Coca-Cola Company, which is the sole supplier of these products or of the concentrates or syrups "
             "required to manufacture these products", "The Coca-Cola Company", "sole supplier"),
            (KINIKSA,
             "Regeneron is currently our sole source manufacturer of ARCALYST drug substance "
             "and will remain so until we qualify Samsung as a replacement CDMO", "Regeneron Pharmaceuticals",
             "sole source manufacturer"),
        )
        for issuer, disclosure, supplier, role in disclosures:
            with self.subTest(issuer=issuer.name):
                result, = extract_dependencies(issuer, disclosure, fiscal_year=2025)
                self.assertEqual(result.supplier, supplier)
                self.assertEqual(disclosure[result.start:result.end], disclosure)
                altered = disclosure.replace(role, "potential provider")
                self.assertEqual(extract_dependencies(issuer, altered, fiscal_year=2025), [])


@unittest.skipUnless(os.getenv("ATLAS_SEC_LIVE_TEST") == "1", "live EDGAR test is opt-in")
class CrossSectorLiveTest(unittest.TestCase):
    def test_full_filings_support_exact_cross_sector_citations(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        with requests.Session() as http, Session(engine) as db:
            client = EdgarClient(http, os.environ["ATLAS_SEC_USER_AGENT"])
            result = import_industry(db, client, 2025, pilots=_CROSS_SECTOR_PILOTS)
            self.assertEqual((result.filings, result.new_filings, result.dependencies), (6, 6, 3))
            self.assertEqual(result.revisions, dict.fromkeys(EXPECTED, 1))
        with Session(engine) as db:
            rows = db.execute(select(EdgarFiling, Document).join(Document, Document.id == EdgarFiling.document_id)).all()
            self.assertEqual({filing.cik for filing, _ in rows}, {i.cik for p in _CROSS_SECTOR_PILOTS for i in p.issuers})
            self.assertTrue(all(len(document.content) > 100_000 for _, document in rows))
            documents = {filing.accession: document for filing, document in rows}
            for slug, (consumer, supplier, channel, accession, digest) in EXPECTED.items():
                record = read_case(db, slug, None)
                dependency, = record.dependencies
                self.assertEqual((dependency.consumer, dependency.supplier, dependency.channel), (consumer, supplier, channel))
                self.assertEqual(dependency.status, "source_reported")
                self.assertEqual([path.company for path in record.paths], [consumer])
                evidence, = dependency.evidence
                document = documents[accession]
                self.assertEqual((evidence.document_id, evidence.publisher, evidence.url), (document.id, consumer, document.url))
                self.assertIn(accession.replace("-", ""), evidence.url)
                self.assertEqual(evidence.excerpt, document.content[evidence.excerpt_start:evidence.excerpt_end])
                self.assertEqual(sha256(" ".join(evidence.excerpt.split()).encode()).hexdigest(), digest)
        aircraft = _V2_PILOTS[len(_PILOTS)]
        with requests.Session() as http, Session(engine) as db:
            client = EdgarClient(http, os.environ["ATLAS_SEC_USER_AGENT"])
            result = import_industry(db, client, 2025, pilots=(aircraft,))
            self.assertEqual((result.filings, result.new_filings, result.dependencies), (2, 0, 1))
            self.assertEqual(result.revisions, {"edgar-commercial-aircraft-2025": 2})
            self.assertEqual(import_industry(db, client, 2025, pilots=(aircraft,)).revisions, result.revisions)
        with Session(engine) as db:
            revision = read_case(db, "edgar-commercial-aircraft-2025", None)
            claim, = revision.dependencies
            self.assertEqual(claim.status, "qualified")
            self.assertEqual({item.stance for item in claim.evidence}, {"supports", "qualifies"})
            agency = next(item for item in claim.evidence if item.stance == "qualifies")
            self.assertEqual(agency.publisher, "Federal Aviation Administration")
            self.assertEqual(agency.excerpt, "Boeing and the FAA will issue airworthiness certificates on alternating weeks.")
            old = read_case(db, revision.slug, 1)
            self.assertEqual(len(old.dependencies[0].evidence), 1)
            signals = discover(db).signals
            change, = [signal for signal in signals if signal.kind == "change"]
            self.assertEqual([finding.revision for finding in change.findings], [1, 2])
            self.assertIn("does not establish", change.uncertainty)
            self.assertTrue(any(signal.kind == "qualification" for signal in signals))
        with requests.Session() as http, Session(engine) as db:
            client = EdgarClient(http, os.environ["ATLAS_SEC_USER_AGENT"])
            self.assertEqual(update_aircraft(db, client), 3)
        with Session(engine) as db:
            current = read_case(db, "edgar-commercial-aircraft-2025", None)
            self.assertEqual(current.as_of, BOEING_REPORT.filed)
            self.assertNotEqual(current.hypothesis, revision.hypothesis)
            self.assertEqual(len(current.dependencies), 1)
            self.assertEqual(len(current.dependencies[0].evidence), 4)
            for filing in (BOEING_REPORT, SOUTHWEST_REPORT):
                citation, = [item for item in current.dependencies[0].evidence if item.url == filing.url]
                document = db.get(Document, citation.document_id)
                self.assertEqual(citation.excerpt, document.content[citation.excerpt_start:citation.excerpt_end])
                self.assertEqual(" ".join(citation.excerpt.split()), PASSAGES[filing][0])
                self.assertEqual(citation.published_at.date(), filing.filed)
            self.assertEqual(len(read_case(db, current.slug, 2).dependencies[0].evidence), 2)
