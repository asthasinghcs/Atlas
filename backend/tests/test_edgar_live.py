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
from research.edgar_dependencies import MARVELL, MICROCHIP, ONSEMI, PERASO, VALENS
from research.read import read_case
from test_edgar import (
    EXPECTED, EUV_SLUG, FOUNDRY_EXPECTED, FOUNDRY_PATHS, FOUNDRY_SLUG, INITIAL_REVISIONS, META, NAVITAS_TSMC,
)


# SHA-256 of the reviewed FY2025 filing passages after collapsing whitespace.
QUALCOMM_PASSAGE = "4c5623e7b109cf7f1cdad35aff0e500f173c7a827c84d6a1fb76654fbc32652d"
CIRRUS_PASSAGE = "c7d91e1fa7ca4cf186db998ec031c6d82f246d90b7468e497360345e1dc404d0"
MAXLINEAR_PASSAGE = "9052ba6d9240a8a18149229553dda51c895387c7872a2361327bed482794bea5"
POWER_PASSAGE = "ff182ee107f2b26f8cd40792968523e2bad6d61f90fc77315dea09413ce7a560"
SITIME_PASSAGE = "cb3cee024bc3faeb932459fa98d5e1439d3e086336d218d1205941bc19deccfb"
NAVITAS_QUALIFIER_HASH = "4bd31b560d05386543b8bc92552f39e22a5e80c9c39738fa3920e2f384fe27a6"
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
    NAVITAS_TSMC: "57607c9baded640c8aefb9dc386344cfe75229ad5c2e20ef27b75e6b33b24b7f",
    ("Navitas Semiconductor", "GlobalFoundries"): "9647f23bf1fa1178a64a0f676e3fa15d4f20fc7c9cc436d2358a79846151d367",
    ("Navitas Semiconductor", "X-FAB Semiconductor Foundries"): "a9a236286d4ac9b4bf7c96c57e78792777128603c0769e89ca56668cd17ae907",
    ("SiTime", "Robert Bosch"): SITIME_PASSAGE,
    ("SiTime", "Teledyne Digital Imaging"): SITIME_PASSAGE,
    ("SiTime", "TSMC"): SITIME_PASSAGE,
    ("SiTime", "United Microelectronics Corporation"): SITIME_PASSAGE,
    ("Valens Semiconductor", "TSMC"): "355256527a3b6ff9c55633000396e35c5a78890a76b2102a4e7fc5dc2a19f65a",
    ("indie Semiconductor", "X-FAB Semiconductor Foundries"): "ddc16e06c565d43fe2b54f9ca16c4a57fbf57e75a808b9a5049f3ca09a398be0",
    ("indie Semiconductor", "HHGrace"): "7d62e7552620391d48c30c6c1c7592f01eea29e213027e59972d1f265ea9f41d",
    ("indie Semiconductor", "TSMC"): "b89f59c2cf2d8072e838828dc644d3061240fe777485374eb1e0192da35770a1",
    ("indie Semiconductor", "GlobalFoundries"): "b89f59c2cf2d8072e838828dc644d3061240fe777485374eb1e0192da35770a1",
    ("Silicon Motion", "TSMC"): "6bb5d796cbe8915c040cc70997015d958291afa24f2477a83f3f918e52cd0f50",
    ("Silicon Motion", "SMIC"): "6bb5d796cbe8915c040cc70997015d958291afa24f2477a83f3f918e52cd0f50",
    ("Ambiq Micro", "TSMC"): "1c8e8c6f62b4f2b5120ec1680c94a4dde79b41d0522b8042ad3c3665c5c70926",
    **dict.fromkeys((('Allegro MicroSystems', 'United Microelectronics Corporation'), ('Allegro MicroSystems', 'Polar Semiconductor'), ('Allegro MicroSystems', 'Tower Semiconductor'), ('Allegro MicroSystems', 'TSMC')),
                    "a312eaa5018d7eb99b9cac89ac4886536ea24317dabb5ce44a3bf7ae2303d5a9"),
    **dict.fromkeys((('QuickLogic', 'GlobalFoundries'), ('QuickLogic', 'TSMC')),
                    "1547590a9f85fa924c1a5b392afc836f527aa1846bae851204044122e4e44a91"),
    **dict.fromkeys((('Impinj', 'TSMC'),),
                    "19ea20a05d5032f28e9493c194bf5abf88ce9f39706d75ccfad7c4eb47f2313b"),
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
            self.assertEqual((result.filings, result.new_filings, result.dependencies), (30, 30, 47))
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
            microchip = " ".join(rows[MICROCHIP.cik][1].content.split())
            self.assertIn("64% of our sales came from products that were produced at outside wafer foundries", microchip)
            valens = " ".join(rows[VALENS.cik][1].content.split())
            self.assertIn("Samsung Foundry to fabricate the future MIPI A-PHY chipsets", valens)

            for dependency in [*euv.dependencies, *foundries.dependencies]:
                pair = (dependency.consumer, dependency.supplier)
                expected_stances = {"supports", "qualifies"} if pair == NAVITAS_TSMC else {"supports"}
                self.assertEqual(len(dependency.evidence), len(expected_stances))
                self.assertEqual({item.stance for item in dependency.evidence}, expected_stances)
                self.assertEqual(dependency.status, "qualified" if pair == NAVITAS_TSMC else "source_reported")
                self.assertEqual(dependency.supporting_sources, 1)
                issuer = next(issuer for issuer in META if issuer.name == dependency.consumer)
                if pair in FOUNDRY_EXPECTED:
                    self.assertEqual(dependency.scope, FOUNDRY_EXPECTED[pair][0])
                document = rows[issuer.cik][1]
                for evidence in dependency.evidence:
                    self.assertEqual(evidence.document_id, document.id)
                    self.assertEqual(evidence.publisher, dependency.consumer)
                    self.assertEqual(evidence.url, document.url)
                    self.assertEqual(
                        document.content[evidence.excerpt_start:evidence.excerpt_end], evidence.excerpt
                    )
                    passage = " ".join(evidence.excerpt.split())
                    if dependency.consumer in EXPECTED:
                        self.assertEqual(passage, EXPECTED[dependency.consumer][1])
                    else:
                        expected_hash = NAVITAS_QUALIFIER_HASH if evidence.stance == "qualifies" else FOUNDRY_PASSAGES[pair]
                        self.assertEqual(sha256(passage.encode()).hexdigest(), expected_hash)
                    print(
                        f"{dependency.consumer} -> {dependency.supplier} ({evidence.stance}): "
                        f"{evidence.excerpt_start}:{evidence.excerpt_end}"
                    )
