from dataclasses import replace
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
from ingestion.edgar import _PILOTS, import_industry
from ingestion.edgar_client import ARCHIVE, SUBMISSIONS, EdgarClient, EdgarError, annual_filing, filing_text
from main import app
from models import Document, EdgarFiling, ResearchRevision
from research.edgar_dependencies import (
    AMBARELLA, AMD, ANALOG_DEVICES, ASML, ASTERA_LABS, BROADCOM, CIRRUS_LOGIC, CREDO,
    GCT, GSI_TECHNOLOGY, INTEL, LAM, MARVELL, MAXLINEAR, MICROCHIP, NAVITAS, NVIDIA,
    ONSEMI, PERASO, POWER_INTEGRATIONS, QUALCOMM, SITIME, TSMC, VALENS,
    ALLEGRO, AMBIQ, IMPINJ, INDIE, QUICKLOGIC, SILICON_MOTION,
    extract_dependencies,
)

FIXTURES = Path(__file__).with_name("fixtures") / "edgar"
USER_AGENT = "Atlas fixture tests fixture@example.test"
EUV_SLUG = "edgar-euv-2025"
FOUNDRY_SLUG = "edgar-wafer-foundry-2025"
INITIAL_REVISIONS = {EUV_SLUG: 1, FOUNDRY_SLUG: 1}
META = {
    ASML: ("0001628280-26-011378", "2026-02-25", "2025-12-31", "asml-20251231.htm"),
    INTEL: ("0000050863-26-000011", "2026-01-23", "2025-12-27", "intc-20251227.htm"),
    LAM: ("0000707549-25-000075", "2025-08-11", "2025-06-29", "lrcx-20250629.htm"),
    AMD: ("0000002488-26-000018", "2026-02-04", "2025-12-27", "amd-20251227.htm"),
    NVIDIA: ("0001045810-25-000023", "2025-02-26", "2025-01-26", "nvda-20250126.htm"),
    TSMC: ("0001628280-26-025362", "2026-04-16", "2025-12-31", "tsm-20251231.htm"),
    ANALOG_DEVICES: ("0000006281-25-000153", "2025-11-25", "2025-11-01", "adi-20251101.htm"),
    BROADCOM: ("0001730168-25-000121", "2025-12-18", "2025-11-02", "avgo-20251102.htm"),
    QUALCOMM: ("0000804328-25-000085", "2025-11-05", "2025-09-28", "qcom-20250928.htm"),
    PERASO: ("0001213900-26-036514", "2026-03-30", "2025-12-31", "ea0282892-10k_peraso.htm"),
    AMBARELLA: ("0000950170-25-046499", "2025-03-28", "2025-01-31", "amba-20250131.htm"),
    CIRRUS_LOGIC: ("0000772406-25-000014", "2025-05-23", "2025-03-29", "crus-20250329.htm"),
    GSI_TECHNOLOGY: ("0001558370-25-008723", "2025-06-18", "2025-03-31", "gsit-20250331x10k.htm"),
    MAXLINEAR: ("0001288469-26-000011", "2026-01-29", "2025-12-31", "mxl-20251231.htm"),
    MARVELL: ("0001835632-25-000057", "2025-03-12", "2025-02-01", "mrvl-20250201.htm"),
    ASTERA_LABS: ("0001736297-26-000010", "2026-02-20", "2025-12-31", "alab-20251231.htm"),
    CREDO: ("0001628280-25-033813", "2025-07-02", "2025-05-03", "crdo-20250503.htm"),
    GCT: ("0001193125-26-124183", "2026-03-25", "2025-12-31", "gcts-20251231.htm"),
    POWER_INTEGRATIONS: ("0000833640-26-000037", "2026-02-06", "2025-12-31", "powi-20251231x10k.htm"),
    ONSEMI: ("0001097864-26-000006", "2026-02-09", "2025-12-31", "on-20251231.htm"),
    NAVITAS: ("0001821769-26-000007", "2026-02-27", "2025-12-31", "nvts-20251231.htm"),
    SITIME: ("0001451809-26-000012", "2026-02-11", "2025-12-31", "sitm-20251231.htm"),
    VALENS: ("0001213900-26-020108", "2026-02-25", "2025-12-31", "ea0276757-20f_valens.htm"),
    MICROCHIP: ("0000827054-25-000077", "2025-05-23", "2025-03-31", "mchp-20250331.htm"),
    INDIE: ("0001193125-26-082535", "2026-02-27", "2025-12-31", "indi-20251231.htm"),
    SILICON_MOTION: ("0001193125-26-197184", "2026-04-30", "2025-12-31", "d17718d20f.htm"),
    AMBIQ: ("0001193125-26-094004", "2026-03-05", "2025-12-31", "ambq-20251231.htm"),
    ALLEGRO: ("0000950170-25-076059", "2025-05-22", "2025-03-28", "algm-20250328.htm"),
    QUICKLOGIC: ("0001437749-26-010089", "2026-03-27", "2025-12-28", "quicklo20251208_10k.htm"),
    IMPINJ: ("0001193125-26-042813", "2026-02-09", "2025-12-31", "pi-20251231.htm"),
}
FOUNDRY_PATHS = [
    "AMD", "NVIDIA", "Analog Devices", "Broadcom", "Qualcomm", "Cirrus Logic", "GSI Technology",
    "MaxLinear", "Astera Labs", "Credo Technology Group", "GCT Semiconductor",
    "Navitas Semiconductor", "SiTime", "Valens Semiconductor",
    "indie Semiconductor", "Silicon Motion", "Ambiq Micro",
    "Allegro MicroSystems", "QuickLogic", "Impinj",
]
NVIDIA_FIXTURE_PASSAGE = "We utilize foundries, such as TSMC and Samsung Electronics, to produce our semiconductor wafers"
BROADCOM_FIXTURE_PASSAGE = (
    "During fiscal year 2025, approximately 95% of the wafers manufactured by our contract manufacturers "
    "were produced by TSMC"
)
QUALCOMM_FIXTURE_FINDING = (
    "One of the primary foundries for digital, analog/mixed-signal, RF and power-management ICs",
    "The primary foundry suppliers for our digital, analog/mixed-signal, RF and PM integrated circuits include "
    "TSMC, Samsung Electronics, and GlobalFoundries",
)
CIRRUS_FIXTURE_FINDING = (
    "One of the primary suppliers of wafers",
    "We use a variety of foundries in the production of wafers, primarily supplied by GlobalFoundries and TSMC",
)
MAXLINEAR_FIXTURE_FINDING = (
    "One of two foundries named for a large portion of products",
    "Currently, a large portion of our products are manufactured by TSMC and UMC "
    "at foundries located in Taiwan, Singapore, and China",
)
CREDO_FIXTURE_PASSAGE = "In fiscal year 2025, we exclusively used TSMC for semiconductor wafer production"
POWER_FIXTURE_FINDING = (
    "One of three contracted foundries for the vast majority of silicon wafers",
    "We contract with three foundries for the manufacture of the vast majority of our silicon wafers: "
    "(1) Lapis Semiconductor Co., Ltd., or Lapis, (2) Seiko Epson Corporation, or Epson, and "
    "(3) X-FAB Semiconductor Foundries AG, or X-FAB",
)
NAVITAS_TSMC = ("Navitas Semiconductor", "TSMC")
NAVITAS_QUALIFICATION = "On July 1, 2025, TSMC announced its intention to cease GaN production in July 2027"
SITIME_FIXTURE_PASSAGE = (
    'We currently rely primarily on Bosch and Teledyne Digital Imaging Inc. ("Teledyne") for our MEMS fabrication, '
    "and primarily on TSMC and UMC for our analog circuits fabrication"
)
FOUNDRY_EXPECTED = {
    ("AMD", "TSMC"): (
        "All microprocessor and GPU wafers at 7 nm or smaller",
        "We rely on TSMC for all wafers for microprocessor and GPU products at 7 nm or smaller nodes",
    ),
    ("AMD", "GlobalFoundries"): (
        "Primary source for microprocessor and GPU wafers above 7 nm",
        "we rely primarily on GlobalFoundries for wafers for microprocessor and GPU products at nodes above 7 nm",
    ),
    ("NVIDIA", "TSMC"): ("Semiconductor wafers (one of multiple named foundries)", NVIDIA_FIXTURE_PASSAGE),
    ("NVIDIA", "Samsung Electronics"): ("Semiconductor wafers (one of multiple named foundries)", NVIDIA_FIXTURE_PASSAGE),
    ("Analog Devices", "TSMC"): (
        "One of the named third-party wafer foundries",
        "We currently source more than half of our wafer requirements annually from third-party wafer foundries, "
        "including TSMC and others",
    ),
    ("Broadcom", "TSMC"): ("Approximately 95% of contract-manufactured wafers in FY2025", BROADCOM_FIXTURE_PASSAGE),
    ("Qualcomm", "TSMC"): QUALCOMM_FIXTURE_FINDING,
    ("Qualcomm", "Samsung Electronics"): QUALCOMM_FIXTURE_FINDING,
    ("Qualcomm", "GlobalFoundries"): QUALCOMM_FIXTURE_FINDING,
    ("Ambarella", "Samsung Electronics"): (
        "Substantial majority of SoCs, with an option for tested die in wafer form",
        "Currently, the substantial majority of our SoCs are supplied by Samsung Electronics "
        "in facilities located in Austin, Texas and South Korea, from whom we have the option to purchase both "
        "fully assembled and tested products as well as tested die in wafer form for assembly",
    ),
    ("Cirrus Logic", "GlobalFoundries"): CIRRUS_FIXTURE_FINDING,
    ("Cirrus Logic", "TSMC"): CIRRUS_FIXTURE_FINDING,
    ("GSI Technology", "TSMC"): (
        "All SRAM and APU wafers under individually negotiated purchase orders",
        "Currently, all of our SRAM and APU wafers are manufactured by TSMC under individually negotiated purchase orders",
    ),
    ("MaxLinear", "TSMC"): MAXLINEAR_FIXTURE_FINDING,
    ("MaxLinear", "United Microelectronics Corporation"): MAXLINEAR_FIXTURE_FINDING,
    ("Astera Labs", "TSMC"): (
        "Fabrication of all integrated circuits",
        "We use a fabless manufacturing model and partner with TSMC to fabricate all of our ICs",
    ),
    ("Credo Technology Group", "TSMC"): (
        "Exclusive producer of semiconductor wafers in FY2025", CREDO_FIXTURE_PASSAGE,
    ),
    ("GCT Semiconductor", "Samsung Electronics"): (
        "28 nm for 4G baseband modems and 8 nm for 5G baseband modems",
        'From Samsung Foundry, we currently use 28 nm mixed-signal and digital Complementary Metal-Oxide-Semiconductor '
        '("CMOS") production processes for 4G baseband modem, and 8 nm technology for 5G baseband modem products',
    ),
    ("GCT Semiconductor", "United Microelectronics Corporation"): (
        "4G baseband, 4G RF and 5G RF",
        "From UMC, we currently use 110 RF production process for 4G RF only, and "
        "40 nm RF, mixed-signal and digital CMOS production processes for 4G baseband, 4G RF and 5G RF",
    ),
    ("GCT Semiconductor", "TSMC"): (
        "40 nm for 4G RF only",
        "From TSMC, we currently use 40 nm RF, mixed-signal and digital CMOS production processes for 4G RF only",
    ),
    ("Power Integrations", "Lapis Semiconductor"): POWER_FIXTURE_FINDING,
    ("Power Integrations", "Seiko Epson"): POWER_FIXTURE_FINDING,
    ("Power Integrations", "X-FAB Semiconductor Foundries"): POWER_FIXTURE_FINDING,
    NAVITAS_TSMC: (
        "GaN wafer fabrication in Taiwan",
        "For GaN products, our existing wafer fabrication partner is TSMC located in Taiwan",
    ),
    ("Navitas Semiconductor", "GlobalFoundries"): (
        "U.S. GaN fabrication partnership", "Our US-based GaN fabrication partner is GlobalFoundries",
    ),
    ("Navitas Semiconductor", "X-FAB Semiconductor Foundries"): (
        "U.S. silicon-carbide product manufacturing", "Our SiC products are manufactured in the United States by X-Fab",
    ),
    ("SiTime", "Robert Bosch"): ("One of the primary MEMS fabricators", SITIME_FIXTURE_PASSAGE),
    ("SiTime", "Teledyne Digital Imaging"): ("One of the primary MEMS fabricators", SITIME_FIXTURE_PASSAGE),
    ("SiTime", "TSMC"): ("One of the primary analog circuit fabricators", SITIME_FIXTURE_PASSAGE),
    ("SiTime", "United Microelectronics Corporation"): ("One of the primary analog circuit fabricators", SITIME_FIXTURE_PASSAGE),
    ("Valens Semiconductor", "TSMC"): (
        "Manufacturing process for which all silicon wafers are designed",
        "As of today, all our silicon wafers, which are the basic element of any semiconductor product, "
        "are designed to be manufactured at TSMC",
    ),
    ("indie Semiconductor", "X-FAB Semiconductor Foundries"): (
        "Mixed-signal and high-voltage foundry services",
        "We contract with X-FAB for mixed signal and high voltage foundry",
    ),
    ("indie Semiconductor", "HHGrace"): (
        "Deeper sub-micron process capabilities with embedded flash memory",
        "HHGrace provides us deeper sub-micron capabilities with embedded Flash Memory",
    ),
    ("indie Semiconductor", "TSMC"): (
        "One of two foundries for several process technologies, including advanced nodes",
        "We use TSMC and Global Foundries as our foundry partners for several process technologies, including advanced nodes",
    ),
    ("indie Semiconductor", "GlobalFoundries"): (
        "One of two foundries for several process technologies, including advanced nodes",
        "We use TSMC and Global Foundries as our foundry partners for several process technologies, including advanced nodes",
    ),
    ("Silicon Motion", "TSMC"): (
        "One of two primary foundries that together manufacture most semiconductors",
        "TSMC and SMIC are currently our primary foundries that manufacture most of our semiconductors",
    ),
    ("Silicon Motion", "SMIC"): (
        "One of two primary foundries that together manufacture most semiconductors",
        "TSMC and SMIC are currently our primary foundries that manufacture most of our semiconductors",
    ),
    ("Ambiq Micro", "TSMC"): (
        "Contracted semiconductor wafer production",
        "We contract with TSMC to produce semiconductor wafers",
    ),
    **dict.fromkeys(
        (('Allegro MicroSystems', 'United Microelectronics Corporation'), ('Allegro MicroSystems', 'Polar Semiconductor'), ('Allegro MicroSystems', 'Tower Semiconductor'), ('Allegro MicroSystems', 'TSMC')),
        ("One of the primary third-party wafer fabricators for IC products",
         'We currently rely on a limited number of third-party wafer fabrication facilities for '
         'the fabrication of semiconductor wafers used in the manufacture of our IC products, '
         'primarily United Microelectronics Corporation (“UMC”), Polar Semiconductor, LLC '
         '(“PSL”), Tower Semiconductor Ltd. (“Tower”) and Taiwan Semiconductor Manufacturing '
         'Company (“TSMC”)'),
    ),
    **dict.fromkeys(
        (('QuickLogic', 'GlobalFoundries'), ('QuickLogic', 'TSMC')),
        ("One of two primary wafer fabricators for commercial products",
         'For our commercial products, we outsource wafer fabrication primarily to '
         'GlobalFoundries and Taiwan Semiconductor Manufacturing Company Limited ("TSMC")'),
    ),
    **dict.fromkeys(
        (('Impinj', 'TSMC'),),
        ("Endpoint IC wafer manufacturing, primarily in Taiwan",
         'Taiwan Semiconductor Manufacturing Company Limited, or TSMC, manufactures our endpoint '
         'IC wafers primarily in Taiwan and has been our supplier since 2003'),
    ),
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

    def test_scoped_passages_and_companies_survive_import_and_api(self):
        session = transport(responses())
        client = EdgarClient(session, USER_AGENT)
        with self.sessions() as db:
            result = import_industry(db, client, 2025)
            self.assertEqual((result.filings, result.new_filings, result.dependencies), (30, 30, 47))
            self.assertEqual(result.revisions, INITIAL_REVISIONS)
            count = db.scalar(select(func.count()).select_from(EdgarFiling))
        self.assertEqual(count, 30)
        self.assertEqual(len(session.get.call_args_list), 60)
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
        foundries = self.http.get(f"/research/{FOUNDRY_SLUG}").json()
        self.assertEqual(foundries["origin"], "edgar")
        self.assertEqual(foundries["as_of"], "2026-04-30")
        self.assertEqual(foundries["anchor"], "TSMC")
        self.assertEqual([path["company"] for path in foundries["paths"]], FOUNDRY_PATHS)
        foundry_links = {(item["consumer"], item["supplier"]): item for item in foundries["dependencies"]}
        self.assertEqual(len(foundries["dependencies"]), len(FOUNDRY_EXPECTED))
        self.assertEqual(set(foundry_links), set(FOUNDRY_EXPECTED))
        for pair, (scope, passage) in FOUNDRY_EXPECTED.items():
            dependency = foundry_links[pair]
            self.assertEqual((dependency["scope"], dependency["channel"]), (scope, "wafer-foundry"))
            expected_evidence = {"supports": passage}
            expected_status = "source_reported"
            if pair == NAVITAS_TSMC:
                expected_evidence["qualifies"] = NAVITAS_QUALIFICATION
                expected_status = "qualified"
            self.assertEqual(dependency["status"], expected_status)
            self.assertEqual(len(dependency["evidence"]), len(expected_evidence))
            self.assertEqual({item["stance"] for item in dependency["evidence"]}, set(expected_evidence))
            for evidence in dependency["evidence"]:
                document = self.http.get(f"/documents/{evidence['document_id']}").json()
                self.assertEqual(evidence["publisher"], pair[0])
                self.assertEqual(evidence["url"], document["url"])
                self.assertEqual(" ".join(evidence["excerpt"].split()), expected_evidence[evidence["stance"]])
                self.assertEqual(
                    document["content"][evidence["excerpt_start"]:evidence["excerpt_end"]], evidence["excerpt"],
                )

        with self.sessions() as db:
            for issuer, phrase in (
                (LAM, "single supplier"), (TSMC, "limited number"), (PERASO, "discontinued the process"),
                (MARVELL, "independent foundries"), (ONSEMI, "third-party contractors"),
                (MICROCHIP, "outside wafer foundries"), (VALENS, "future MIPI A-PHY chipsets"),
            ):
                filing = db.scalar(select(EdgarFiling).where(EdgarFiling.cik == issuer.cik))
                self.assertIn(phrase, db.get(Document, filing.document_id).content)

    def test_repeat_uses_stored_filings_and_keeps_both_revisions(self):
        client = EdgarClient(transport(responses()), USER_AGENT)
        with self.sessions() as db:
            import_industry(db, client, 2025)
            client.session.get.reset_mock()
            result = import_industry(db, client, 2025)
            self.assertEqual(result.new_filings, 0)
            self.assertEqual(result.revisions, INITIAL_REVISIONS)
            self.assertEqual(client.session.get.call_count, 30)
            self.assertEqual(db.scalar(select(func.count()).select_from(Document)), 30)
            self.assertEqual(db.scalar(select(func.count()).select_from(ResearchRevision)), 2)

    def test_discovery_groups_shared_exposure_across_filing_publishers(self):
        client = EdgarClient(transport(responses()), USER_AGENT)
        with self.sessions() as db:
            import_industry(db, client, 2025)
        response = self.http.get("/research/discovery/")
        self.assertEqual(response.status_code, 200)
        signals = response.json()["signals"]
        shared = next(signal for signal in signals if signal["kind"] == "shared_supplier" and signal["title"].startswith("TSMC"))
        findings = shared["findings"]
        self.assertGreaterEqual(len({row["dependency"]["consumer"] for row in findings}), 2)
        self.assertEqual({row["dependency"]["channel"] for row in findings}, {"wafer-foundry"})
        self.assertGreaterEqual(len({
            evidence["publisher"] for row in findings for evidence in row["dependency"]["evidence"]
            if evidence["stance"] == "supports"
        }), 2)
        self.assertIn("unverified", shared["uncertainty"])

    def test_expanded_pilot_keeps_the_already_imported_euv_revision(self):
        client = EdgarClient(transport(responses()), USER_AGENT)
        with self.sessions() as db:
            with patch("ingestion.edgar._PILOTS", _PILOTS[:1]):
                baseline = import_industry(db, client, 2025)
            self.assertEqual((baseline.new_filings, baseline.revisions), (3, {EUV_SLUG: 1}))

            expanded = import_industry(db, client, 2025)
            self.assertEqual((expanded.new_filings, expanded.revisions), (27, INITIAL_REVISIONS))

    def test_expansion_preserves_the_previous_foundry_revision_and_citations(self):
        client = EdgarClient(transport(responses()), USER_AGENT)
        euv, foundry = _PILOTS
        baseline_pilots = (
            euv, replace(foundry, issuers=(
                AMD, NVIDIA, TSMC, ANALOG_DEVICES, BROADCOM, QUALCOMM, PERASO,
                AMBARELLA, CIRRUS_LOGIC, GSI_TECHNOLOGY, MAXLINEAR, MARVELL,
                ASTERA_LABS, CREDO, GCT, POWER_INTEGRATIONS, ONSEMI,
                NAVITAS, SITIME, VALENS, MICROCHIP, INDIE, SILICON_MOTION, AMBIQ,
            )),
        )
        with self.sessions() as db:
            with patch("ingestion.edgar._PILOTS", baseline_pilots):
                baseline = import_industry(db, client, 2025)
            self.assertEqual((baseline.new_filings, baseline.dependencies, baseline.revisions), (27, 40, INITIAL_REVISIONS))

            expanded = import_industry(db, client, 2025)
            self.assertEqual(
                (expanded.new_filings, expanded.dependencies, expanded.revisions),
                (3, 47, {EUV_SLUG: 1, FOUNDRY_SLUG: 2}),
            )

        previous = self.http.get(f"/research/{FOUNDRY_SLUG}", params={"version": 1}).json()
        latest = self.http.get(f"/research/{FOUNDRY_SLUG}").json()
        self.assertEqual(len(previous["dependencies"]), 38)
        for dependency in previous["dependencies"]:
            updated = next(
                item for item in latest["dependencies"]
                if (item["consumer"], item["supplier"]) == (dependency["consumer"], dependency["supplier"])
            )
            self.assertEqual(
                [{key: value for key, value in item.items() if key != "id"} for item in updated["evidence"]],
                [{key: value for key, value in item.items() if key != "id"} for item in dependency["evidence"]],
            )

    def test_previously_imported_filing_can_gain_a_dependency_from_cached_text(self):
        client = EdgarClient(transport(responses()), USER_AGENT)
        with self.sessions() as db:
            with patch("ingestion.edgar.extract_dependencies", side_effect=lambda issuer, text, **kwargs: (
                [] if issuer == ASML else extract_dependencies(issuer, text, **kwargs)
            )):
                first = import_industry(db, client, 2025)
            self.assertEqual((first.new_filings, first.dependencies, first.revisions), (30, 46, INITIAL_REVISIONS))

            client.session.get.reset_mock()
            corrected = import_industry(db, client, 2025)
            self.assertEqual(
                (corrected.new_filings, corrected.dependencies, corrected.revisions),
                (0, 47, {EUV_SLUG: 2, FOUNDRY_SLUG: 1}),
            )
            self.assertEqual(client.session.get.call_count, 30)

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
        filing = annual_filing(submissions(IMPINJ), IMPINJ, 2025)
        routes[filing.url] = 429
        with self.sessions() as db:
            with self.assertRaisesRegex(EdgarError, "HTTP 429"):
                import_industry(db, EdgarClient(transport(routes), USER_AGENT), 2025)
            self.assertEqual(db.scalar(select(func.count()).select_from(Document)), 0)
            self.assertEqual(db.scalar(select(func.count()).select_from(ResearchRevision)), 0)

    def test_all_unmatched_filings_are_stored_without_creating_a_case(self):
        routes = responses()
        for issuer in (
            ASML, INTEL, AMD, NVIDIA, ANALOG_DEVICES, BROADCOM, QUALCOMM,
            AMBARELLA, CIRRUS_LOGIC, GSI_TECHNOLOGY, MAXLINEAR, ASTERA_LABS, CREDO, GCT, POWER_INTEGRATIONS,
            NAVITAS, SITIME, VALENS, INDIE, SILICON_MOTION, AMBIQ, ALLEGRO, QUICKLOGIC, IMPINJ,
        ):
            filing = annual_filing(submissions(issuer), issuer, 2025)
            routes[filing.url] = (
                f'<ix:nonNumeric name="dei:EntityCentralIndexKey">{issuer.cik}</ix:nonNumeric>'
                "<p>Our unnamed suppliers are important.</p>"
            ).encode()
        with self.sessions() as db:
            result = import_industry(db, EdgarClient(transport(routes), USER_AGENT), 2025)
            self.assertEqual((result.filings, result.dependencies, result.revisions), (30, 0, {}))
            self.assertEqual(db.scalar(select(func.count()).select_from(Document)), 30)
        for slug in INITIAL_REVISIONS:
            self.assertEqual(self.http.get(f"/research/{slug}").status_code, 404)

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
                self.assertEqual(extract_dependencies(INTEL, text), [])
        self.assertEqual(extract_dependencies(LAM, passage), [])
        self.assertEqual(extract_dependencies(ASML, passage), [])

    def test_foundry_mentions_and_different_product_scopes_are_withheld(self):
        for issuer, text in (
            (AMD, FOUNDRY_EXPECTED[("AMD", "TSMC")][1].replace("7 nm", "14 nm")),
            (NVIDIA, f"It is not true that\n{NVIDIA_FIXTURE_PASSAGE}."),
            (NVIDIA, NVIDIA_FIXTURE_PASSAGE.replace("semiconductor wafers", "memory")),
            (NVIDIA, NVIDIA_FIXTURE_PASSAGE.replace("Samsung Electronics", "Samsung Display")),
            (TSMC, NVIDIA_FIXTURE_PASSAGE),
            (QUALCOMM, QUALCOMM_FIXTURE_FINDING[1].replace("foundry suppliers", "assembly suppliers")),
            (QUALCOMM, QUALCOMM_FIXTURE_FINDING[1].replace("Samsung Electronics", "Samsung Display")),
            (AMBARELLA, FOUNDRY_EXPECTED[("Ambarella", "Samsung Electronics")][1].replace(
                "tested die in wafer form for assembly", "technical support for assembly",
            )),
            (CIRRUS_LOGIC, CIRRUS_FIXTURE_FINDING[1].replace("in the production of wafers", "to test our wafers")),
            (GSI_TECHNOLOGY, FOUNDRY_EXPECTED[("GSI Technology", "TSMC")][1].replace(
                "are manufactured", "will be manufactured",
            )),
            (MAXLINEAR, MAXLINEAR_FIXTURE_FINDING[1].replace("at foundries", "at packaging facilities")),
            (MARVELL, CIRRUS_FIXTURE_FINDING[1]),
            (ASTERA_LABS, FOUNDRY_EXPECTED[("Astera Labs", "TSMC")][1].replace("fabricate", "test")),
            (GCT, FOUNDRY_EXPECTED[("GCT Semiconductor", "TSMC")][1].replace("4G RF only", "5G RF")),
            (GCT, "TSMC and Samsung Foundry are among the leading companies in the industry."),
            (POWER_INTEGRATIONS, POWER_FIXTURE_FINDING[1].replace("manufacture", "testing")),
            (NAVITAS, NAVITAS_QUALIFICATION),
            (SITIME, SITIME_FIXTURE_PASSAGE.replace("analog circuits fabrication", "analog circuits testing")),
            (VALENS, "We announced a partnership with Samsung Foundry to make future chipsets."),
        ):
            with self.subTest(issuer=issuer.name, text=text):
                self.assertEqual(extract_dependencies(issuer, text), [])

    def test_broadcom_share_requires_the_filing_year_and_contract_wafer_denominator(self):
        passage = BROADCOM_FIXTURE_PASSAGE
        self.assertEqual(extract_dependencies(BROADCOM, passage), [])
        for disclosure in (
            passage.replace("2025", "2024"),
            passage.replace("by our contract manufacturers", "by us"),
            passage.replace("95%", "105%"),
        ):
            with self.subTest(disclosure=disclosure):
                self.assertEqual(extract_dependencies(BROADCOM, disclosure, fiscal_year=2025), [])
        updated = passage.replace("2025", "2026").replace("95%", "94.5%")
        dependency, = extract_dependencies(BROADCOM, updated, fiscal_year=2026)
        self.assertEqual(dependency.scope, "Approximately 94.5% of contract-manufactured wafers in FY2026")

    def test_credo_exclusivity_requires_the_disclosed_fiscal_year(self):
        statement = CREDO_FIXTURE_PASSAGE
        self.assertEqual(extract_dependencies(CREDO, statement, fiscal_year=2026), [])
        updated = statement.replace("2025", "2026")
        dependency, = extract_dependencies(CREDO, updated, fiscal_year=2026)
        self.assertEqual(dependency.scope, "Exclusive producer of semiconductor wafers in FY2026")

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
                    self.assertEqual((result.new_filings, result.dependencies), (30, 47))
                    self.assertEqual(result.revisions, INITIAL_REVISIONS)
                with sessionmaker(bind=engine)() as db:
                    self.assertEqual(db.scalar(select(func.count()).select_from(EdgarFiling)), 30)
                    self.assertEqual(db.scalar(select(ResearchRevision.origin)), "edgar")
            finally:
                engine.dispose()
        finally:
            with admin.begin() as connection:
                connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
