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
from ingestion.edgar_client import ARCHIVE, EdgarClient
from models import Document, EdgarFiling
from research.edgar_dependencies import PERASO
from research.read import read_case
from test_edgar import EXPECTED, EUV_SLUG, FOUNDRY_EXPECTED, FOUNDRY_PATHS, FOUNDRY_SLUG, INITIAL_REVISIONS, META


# SHA-256 of the reviewed FY2025 filing passages after collapsing whitespace.
QUALCOMM_PASSAGE = "4c5623e7b109cf7f1cdad35aff0e500f173c7a827c84d6a1fb76654fbc32652d"
FOUNDRY_PASSAGES = {
    ("AMD", "TSMC"): "57b399d6d6833abb3128de3217b6515cb1d8b265263ff668f02440f59e08d882",
    ("AMD", "GlobalFoundries"): "3f6e72dfada864fb372c54c7dbfce53c46b02404a9a82fbe863f669ddd7f9670",
    ("NVIDIA", "TSMC"): "c370932b8b08aa992c536f0c3a05ced2b325c54a3ca248eb4e9f3efd69fdea30",
    ("NVIDIA", "Samsung Electronics"): "c370932b8b08aa992c536f0c3a05ced2b325c54a3ca248eb4e9f3efd69fdea30",
    ("Analog Devices", "TSMC"): "a505d61ab241cf0c6a5b529aa86dee1e3ce01d976c0e8c65b3beab2001a3c83a",
    ("Broadcom", "TSMC"): "ad958ff0bd091524af7684234449a268c2855f7697bcb9d809db9c4fac03f104",
    ("Qualcomm", "TSMC"): QUALCOMM_PASSAGE,
    ("Qualcomm", "Samsung Electronics"): QUALCOMM_PASSAGE,
    ("Qualcomm", "GlobalFoundries"): QUALCOMM_PASSAGE,
}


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
            self.assertEqual((result.filings, result.new_filings, result.dependencies), (10, 10, 11))
            self.assertEqual(result.revisions, INITIAL_REVISIONS)

        with Session(engine) as db:
            euv = read_case(db, EUV_SLUG, None)
            foundries = read_case(db, FOUNDRY_SLUG, None)
            self.assertIsNotNone(euv)
            self.assertIsNotNone(foundries)
            self.assertEqual([path.company for path in euv.paths], ["ASML", "Intel"])
            self.assertEqual([path.company for path in foundries.paths], FOUNDRY_PATHS)
            self.assertEqual(
                {(dependency.consumer, dependency.supplier) for dependency in euv.dependencies},
                {(consumer, data[0]) for consumer, data in EXPECTED.items()},
            )
            self.assertEqual(
                {(dependency.consumer, dependency.supplier) for dependency in foundries.dependencies},
                set(FOUNDRY_PASSAGES),
            )

            rows = {
                filing.cik: (filing, document)
                for filing, document in db.execute(
                    select(EdgarFiling, Document).join(Document, Document.id == EdgarFiling.document_id)
                )
            }
            self.assertEqual(set(rows), {issuer.cik for issuer in META})
            for issuer, (accession, filed, period, filename) in META.items():
                filing, document = rows[issuer.cik]
                self.assertEqual(filing.accession, accession)
                self.assertEqual(filing.filed.isoformat(), filed)
                self.assertEqual(filing.period.isoformat(), period)
                self.assertEqual(document.url, f"{ARCHIVE}/{issuer.cik}/{accession.replace('-', '')}/{filename}")
                self.assertGreater(len(document.content), 100_000, f"Expected a full filing for {issuer.name}")
                digest = sha256(document.content.encode()).hexdigest()
                print(f"{issuer.name} {accession}: {len(document.content)} characters, SHA-256 {digest}")
            peraso = " ".join(rows[PERASO.cik][1].content.split())
            self.assertIn(
                "TSMC, the sole foundry that manufactured the wafers used to produce our memory IC products, "
                "discontinued the foundry process used to produce such wafers.",
                peraso,
            )

            for dependency in [*euv.dependencies, *foundries.dependencies]:
                evidence, = dependency.evidence
                document = db.get(Document, evidence.document_id)
                issuer = next(issuer for issuer in META if issuer.name == dependency.consumer)
                self.assertEqual(document.id, rows[issuer.cik][1].id)
                self.assertEqual(evidence.publisher, dependency.consumer)
                self.assertEqual(evidence.url, document.url)
                self.assertEqual(
                    document.content[evidence.excerpt_start:evidence.excerpt_end], evidence.excerpt
                )
                passage = " ".join(evidence.excerpt.split())
                if dependency.consumer in EXPECTED:
                    self.assertEqual(passage, EXPECTED[dependency.consumer][1])
                else:
                    pair = (dependency.consumer, dependency.supplier)
                    self.assertEqual(dependency.scope, FOUNDRY_EXPECTED[pair][0])
                    self.assertEqual(sha256(passage.encode()).hexdigest(), FOUNDRY_PASSAGES[pair])
                print(
                    f"{dependency.consumer} -> {dependency.supplier}: "
                    f"{evidence.excerpt_start}:{evidence.excerpt_end}"
                )
