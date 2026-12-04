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
from research.edgar_dependencies import MARVELL, ONSEMI, PERASO
from research.read import read_case
from test_edgar import EXPECTED, EUV_SLUG, FOUNDRY_EXPECTED, FOUNDRY_PATHS, FOUNDRY_SLUG, INITIAL_REVISIONS, META


# SHA-256 of the reviewed FY2025 filing passages after collapsing whitespace.
QUALCOMM_PASSAGE = "4c5623e7b109cf7f1cdad35aff0e500f173c7a827c84d6a1fb76654fbc32652d"
CIRRUS_PASSAGE = "c7d91e1fa7ca4cf186db998ec031c6d82f246d90b7468e497360345e1dc404d0"
MAXLINEAR_PASSAGE = "9052ba6d9240a8a18149229553dda51c895387c7872a2361327bed482794bea5"
POWER_PASSAGE = "ff182ee107f2b26f8cd40792968523e2bad6d61f90fc77315dea09413ce7a560"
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
    ("Ambarella", "Samsung Electronics"): "e6b89573d76597c3d54c7e6204f2e1e36b649fdf38cabcb339f888fa4935612a",
    ("Cirrus Logic", "GlobalFoundries"): CIRRUS_PASSAGE,
    ("Cirrus Logic", "TSMC"): CIRRUS_PASSAGE,
    ("GSI Technology", "TSMC"): "cfd49335cfe0d46bafd0d20ce05c0041ebb0abc1645082d041f2ed6d1f8e7f0d",
    ("MaxLinear", "TSMC"): MAXLINEAR_PASSAGE,
    ("MaxLinear", "United Microelectronics Corporation"): MAXLINEAR_PASSAGE,
    ("Astera Labs", "TSMC"): "d705e1795a8e2af671c7d573793125d69c6aa907bf5309608b1668aea991d0c0",
    ("Credo Technology Group", "TSMC"): "056761c9c5bc19f20c563f996e657671f5e4d983ad4b5bb988b0957e147a6b10",
    ("GCT Semiconductor", "Samsung Electronics"): "708bbc5c7fec694eb08ff74495d80d69406692762e71e0e5d8e653214ac1eb22",
    ("GCT Semiconductor", "United Microelectronics Corporation"): "485ae82b3a980e02d73e49f8c467dfdf09d59bc423e41018f0313e5f5798f048",
    ("GCT Semiconductor", "TSMC"): "ee9cfb3a008a43dcb70b6ed179bf040782fc4f11967d6051196099a05964111d",
    ("Power Integrations", "Lapis Semiconductor"): POWER_PASSAGE,
    ("Power Integrations", "Seiko Epson"): POWER_PASSAGE,
    ("Power Integrations", "X-FAB Semiconductor Foundries"): POWER_PASSAGE,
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
            self.assertEqual((result.filings, result.new_filings, result.dependencies), (20, 20, 25))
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
            marvell = " ".join(rows[MARVELL.cik][1].content.split())
            self.assertIn("engage independent foundries to manufacture integrated circuits", marvell)
            onsemi = " ".join(rows[ONSEMI.cik][1].content.split())
            self.assertIn(
                "We use third-party contractors for some of our manufacturing activities, primarily for wafer fabrication",
                onsemi,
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
