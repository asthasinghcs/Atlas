"""Opt-in acceptance test for the complete FY2025 SEC filings."""
from hashlib import sha256
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from alembic import command
from alembic.config import Config
import requests
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from ingestion.edgar import import_industry
from ingestion.edgar_client import EdgarClient
from models import Document, EdgarFiling
from research.read import read_case
from test_edgar import EXPECTED, META


@unittest.skipUnless(os.getenv("ATLAS_SEC_LIVE_TEST") == "1", "live EDGAR test is opt-in")
class LiveEdgarTest(unittest.TestCase):
    def test_full_filings_match_the_verified_fy2025_disclosures(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        with patch("db.database.engine", engine):
            command.upgrade(config, "head")

        with requests.Session() as http, Session(engine) as db:
            client = EdgarClient(http, os.getenv("ATLAS_SEC_USER_AGENT", ""))
            result = import_industry(db, client, 2025)
            self.assertEqual((result.filings, result.new_filings, result.dependencies), (3, 3, 2))

        with Session(engine) as db:
            case = read_case(db, "edgar-euv-2025", None)
            self.assertIsNotNone(case)
            self.assertEqual([path.company for path in case.paths], ["ASML", "Intel"])
            self.assertEqual({dependency.consumer for dependency in case.dependencies}, set(EXPECTED))

            rows = {
                filing.cik: (filing, document)
                for filing, document in db.execute(
                    select(EdgarFiling, Document).join(Document, Document.id == EdgarFiling.document_id)
                )
            }
            self.assertEqual(set(rows), {issuer.cik for issuer in META})
            for issuer, (accession, _, _, filename) in META.items():
                filing, document = rows[issuer.cik]
                self.assertEqual(filing.accession, accession)
                self.assertTrue(document.url.endswith(f"/{filename}"))
                self.assertGreater(len(document.content), 100_000, f"Expected a full filing for {issuer.name}")
                digest = sha256(document.content.encode()).hexdigest()
                print(f"{issuer.name} {accession}: {len(document.content)} characters, SHA-256 {digest}")

            for dependency in case.dependencies:
                supplier, passage = EXPECTED[dependency.consumer]
                self.assertEqual(dependency.supplier, supplier)
                self.assertEqual(len(dependency.evidence), 1)
                evidence = dependency.evidence[0]
                document = db.get(Document, evidence.document_id)
                self.assertEqual(evidence.publisher, dependency.consumer)
                self.assertEqual(" ".join(evidence.excerpt.split()), passage)
                self.assertEqual(evidence.url, document.url)
                self.assertEqual(
                    document.content[evidence.excerpt_start:evidence.excerpt_end], evidence.excerpt
                )
