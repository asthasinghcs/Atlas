from dataclasses import dataclass
import re

from ingestion.edgar_client import Issuer

ASML = Issuer(937966, "ASML", "20-F")
INTEL = Issuer(50863, "Intel", "10-K")
LAM = Issuer(707549, "Lam Research", "10-K")
AMD = Issuer(2488, "AMD", "10-K")
NVIDIA = Issuer(1045810, "NVIDIA", "10-K")
TSMC = Issuer(1046179, "TSMC", "20-F")
ANALOG_DEVICES = Issuer(6281, "Analog Devices", "10-K")
BROADCOM = Issuer(1730168, "Broadcom", "10-K")
QUALCOMM = Issuer(804328, "Qualcomm", "10-K")
PERASO = Issuer(890394, "Peraso", "10-K")
AMBARELLA = Issuer(1280263, "Ambarella", "10-K")
CIRRUS_LOGIC = Issuer(772406, "Cirrus Logic", "10-K")
GSI_TECHNOLOGY = Issuer(1126741, "GSI Technology", "10-K")
MAXLINEAR = Issuer(1288469, "MaxLinear", "10-K")
MARVELL = Issuer(1835632, "Marvell", "10-K")
ASTERA_LABS = Issuer(1736297, "Astera Labs", "10-K")
CREDO = Issuer(1807794, "Credo Technology Group", "10-K")
GCT = Issuer(1851961, "GCT Semiconductor", "10-K")
POWER_INTEGRATIONS = Issuer(833640, "Power Integrations", "10-K")
ONSEMI = Issuer(1097864, "onsemi", "10-K")
NAVITAS = Issuer(1821769, "Navitas Semiconductor", "10-K")
SITIME = Issuer(1451809, "SiTime", "10-K")
VALENS = Issuer(1863006, "Valens Semiconductor", "20-F")
MICROCHIP = Issuer(827054, "Microchip Technology", "10-K")

INDIE = Issuer(1841925, "indie Semiconductor", "10-K")
SILICON_MOTION = Issuer(1329394, "Silicon Motion", "20-F")
AMBIQ = Issuer(1500412, "Ambiq Micro", "10-K")

ALLEGRO = Issuer(866291, "Allegro MicroSystems", "10-K")
QUICKLOGIC = Issuer(882508, "QuickLogic", "10-K")
IMPINJ = Issuer(1114995, "Impinj", "10-K")

SOUTHWEST = Issuer(92380, "Southwest Airlines", "10-K")
BOEING = Issuer(12927, "Boeing", "10-K")
COKE_CONSOLIDATED = Issuer(317540, "Coca-Cola Consolidated", "10-K")
COCA_COLA = Issuer(21344, "The Coca-Cola Company", "10-K")
KINIKSA = Issuer(1730430, "Kiniksa Pharmaceuticals", "10-K")
REGENERON = Issuer(872589, "Regeneron Pharmaceuticals", "10-K")

OPTICS_SUPPLIER = "Carl Zeiss SMT"
AIRCRAFT_CHANNEL = "commercial-aircraft"
BEVERAGE_CHANNEL = "beverage-supply"
PHARMA_CHANNEL = "drug-substance"
EUV_CHANNEL = "euv-lithography"
FOUNDRY_CHANNEL = "wafer-foundry"
_TSMC_NAME = r"(?:Taiwan Semiconductor Manufacturing Company(?: Limited)? \(TSMC\)|TSMC)"


@dataclass(frozen=True)
class DisclosureRule:
    suppliers: tuple[str, ...]
    scope: str
    channel: str
    pattern: re.Pattern[str]
    qualifier: re.Pattern[str] | None = None


@dataclass(frozen=True)
class SourceSpan:
    start: int
    end: int
    line: int


@dataclass(frozen=True)
class ReportedDependency:
    consumer: str
    supplier: str
    scope: str
    channel: str
    start: int
    end: int
    line: int
    qualification: SourceSpan | None = None


def disclosure_pattern(pattern: str) -> re.Pattern[str]:
    # SEC HTML may put each visual line in a separate block.
    return re.compile(r"(?<![\w-])(?:" + pattern.replace(" ", r"[ \n]+") + r")(?![\w-])", re.IGNORECASE)


_SITIME_FABRICATORS = disclosure_pattern(
    r"We currently rely primarily on Bosch and Teledyne Digital Imaging Inc\. "
    r'\(["“]Teledyne["”]\) for our MEMS fabrication, and primarily on TSMC and UMC for our analog circuits fabrication'
)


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
    ANALOG_DEVICES: (
        DisclosureRule(
            (TSMC.name,), "One of the named third-party wafer foundries", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We currently source more than half of our wafer requirements annually from "
                r"third-party wafer(?: fabrication)? foundries, (?:including|such as) "
                + _TSMC_NAME + r" and others"
            ),
        ),
    ),
    BROADCOM: (
        DisclosureRule(
            (TSMC.name,), "Approximately {share}% of contract-manufactured wafers in FY{fiscal_year}", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"During fiscal year (?P<fiscal_year>[0-9]{4}), approximately "
                r"(?P<share>100(?:\.0{1,2})?|[1-9][0-9]?(?:\.[0-9]{1,2})?)% of the wafers manufactured "
                r"by our (?:CMs|contract manufacturers) were produced by TSMC"
            ),
        ),
    ),
    QUALCOMM: (
        DisclosureRule(
            (TSMC.name, "Samsung Electronics", "GlobalFoundries"),
            "One of the primary foundries for digital, analog/mixed-signal, RF and power-management ICs",
            FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"The primary foundry suppliers for our (?:various )?"
                r"digital, analog/mixed-signal, RF and PM integrated circuits include "
                + _TSMC_NAME + r", Samsung Electronics,? and Global(?: )?Foundries"
            ),
        ),
    ),
    AMBARELLA: (
        DisclosureRule(
            ("Samsung Electronics",), "Substantial majority of SoCs, with an option for tested die in wafer form",
            FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"Currently, the substantial majority of our SoCs are supplied by "
                r'Samsung Electronics(?: Corporation \(["“]Samsung["”]\))? '
                r"in facilities located in Austin, Texas and South Korea, from whom we have the option "
                r"to purchase both fully(?:-| )assembled and tested products as well as tested die in wafer form for assembly"
            ),
        ),
    ),
    CIRRUS_LOGIC: (
        DisclosureRule(
            ("GlobalFoundries", TSMC.name), "One of the primary suppliers of wafers", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We use a variety of foundries in the production of wafers, primarily supplied by "
                r'GlobalFoundries(?: Inc\.,? \(["“]GlobalFoundries["”]\))? and '
                r'(?:Taiwan Semiconductor Manufacturing Company,? Limited \(["“]TSMC["”]\)|TSMC)'
            ),
        ),
    ),
    GSI_TECHNOLOGY: (
        DisclosureRule(
            (TSMC.name,), "All SRAM and APU wafers under individually negotiated purchase orders", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"Currently, all of our SRAM and APU wafers are manufactured by TSMC "
                r"under individually negotiated purchase orders"
            ),
        ),
    ),
    MAXLINEAR: (
        DisclosureRule(
            (TSMC.name, "United Microelectronics Corporation"),
            "One of two foundries named for a large portion of products", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"Currently, a large portion of our products are manufactured by TSMC,? and UMC,? "
                r"at foundries located in Taiwan, Singapore, and China"
            ),
        ),
    ),
    ASTERA_LABS: (
        DisclosureRule(
            (TSMC.name,), "Fabrication of all integrated circuits", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We use a fabless manufacturing model and partner with TSMC to fabricate all of our ICs"
            ),
        ),
    ),
    CREDO: (
        DisclosureRule(
            (TSMC.name,), "Exclusive producer of semiconductor wafers in FY{fiscal_year}", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"In fiscal year (?P<fiscal_year>[0-9]{4}), we exclusively used "
                + _TSMC_NAME + r" for semiconductor wafer production"
            ),
        ),
    ),
    GCT: (
        DisclosureRule(
            ("Samsung Electronics",), "28 nm for 4G baseband modems and 8 nm for 5G baseband modems",
            FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"From Samsung Foundry, we currently use 28(?: )?nm mixed-signal and digital "
                r'Complementary Metal-Oxide-Semiconductor \(["“]CMOS["”]\) production processes '
                r"for 4G baseband modem, and 8(?: )?nm technology for 5G baseband modem products"
            ),
        ),
        DisclosureRule(
            ("United Microelectronics Corporation",), "4G baseband, 4G RF and 5G RF", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"From UMC, we currently use 110 RF production process for 4G RF only, and "
                r"40(?: )?nm RF, mixed-signal and digital CMOS production processes for 4G baseband, 4G RF and 5G RF"
            ),
        ),
        DisclosureRule(
            (TSMC.name,), "40 nm for 4G RF only", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"From TSMC, we currently use 40(?: )?nm RF, mixed-signal and digital CMOS production processes "
                r"for 4G RF only"
            ),
        ),
    ),
    POWER_INTEGRATIONS: (
        DisclosureRule(
            ("Lapis Semiconductor", "Seiko Epson", "X-FAB Semiconductor Foundries"),
            "One of three contracted foundries for the vast majority of silicon wafers", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We contract with three foundries for the manufacture of the vast majority of our silicon wafers: "
                r"\(1\) Lapis Semiconductor Co\., Ltd\., or Lapis, (?:\(formerly OKI Electric Industry\), )?"
                r"\(2\) Seiko Epson Corporation, or Epson,? and \(3\) X-FAB Semiconductor Foundries AG, or X-FAB"
            ),
        ),
    ),
    NAVITAS: (
        DisclosureRule(
            (TSMC.name,), "GaN wafer fabrication in Taiwan", FOUNDRY_CHANNEL,
            disclosure_pattern(r"For GaN products, our existing wafer fabrication partner is TSMC located in Taiwan"),
            qualifier=disclosure_pattern(
                r"On July 1, 2025, TSMC announced its intention to cease GaN production in July 2027"
            ),
        ),
        DisclosureRule(
            ("GlobalFoundries",), "U.S. GaN fabrication partnership", FOUNDRY_CHANNEL,
            disclosure_pattern(r"Our US(?:-| )based GaN fabrication partner is GlobalFoundries"),
        ),
        DisclosureRule(
            ("X-FAB Semiconductor Foundries",), "U.S. silicon-carbide product manufacturing", FOUNDRY_CHANNEL,
            disclosure_pattern(r"Our SiC products are manufactured in the United States by X-Fab"),
        ),
    ),
    SITIME: (
        DisclosureRule(
            ("Robert Bosch", "Teledyne Digital Imaging"), "One of the primary MEMS fabricators", FOUNDRY_CHANNEL,
            _SITIME_FABRICATORS,
        ),
        DisclosureRule(
            (TSMC.name, "United Microelectronics Corporation"), "One of the primary analog circuit fabricators",
            FOUNDRY_CHANNEL,
            _SITIME_FABRICATORS,
        ),
    ),
    VALENS: (
        DisclosureRule(
            (TSMC.name,), "Manufacturing process for which all silicon wafers are designed", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"As of today, all our silicon wafers, which are the basic element of any semiconductor product, "
                r"are designed to be manufactured at TSMC"
            ),
        ),
    ),
    INDIE: (
        DisclosureRule(
            ("X-FAB Semiconductor Foundries",),
            "Mixed-signal and high-voltage foundry services", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We contract with X-FAB for mixed signal and high voltage foundry"
            ),
        ),
        DisclosureRule(
            ("HHGrace",),
            "Deeper sub-micron process capabilities with embedded flash memory", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"HHGrace provides us deeper sub-micron capabilities with embedded Flash Memory"
            ),
        ),
        DisclosureRule(
            (TSMC.name, "GlobalFoundries"),
            "One of two foundries for several process technologies, including advanced nodes", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We use TSMC and Global Foundries as our foundry partners for several process technologies, including advanced nodes"
            ),
        ),
    ),
    SILICON_MOTION: (
        DisclosureRule(
            (TSMC.name, "SMIC"),
            "One of two primary foundries that together manufacture most semiconductors", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"TSMC and SMIC are currently our primary foundries that manufacture most of our semiconductors"
            ),
        ),
    ),
    AMBIQ: (
        DisclosureRule(
            (TSMC.name,),
            "Contracted semiconductor wafer production", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r"We contract with TSMC to produce semiconductor wafers"
            ),
        ),
    ),
    ALLEGRO: (
        DisclosureRule(
            ("United Microelectronics Corporation", "Polar Semiconductor", "Tower Semiconductor", TSMC.name),
            "One of the primary third-party wafer fabricators for IC products", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r'We currently rely on a limited number of third-party wafer fabrication facilities for '
                r'the fabrication of semiconductor wafers used in the manufacture of our IC products, '
                r'primarily United Microelectronics Corporation \(“UMC”\), Polar Semiconductor, LLC '
                r'\(“PSL”\), Tower Semiconductor Ltd\. \(“Tower”\) and Taiwan Semiconductor Manufacturing '
                r'Company \(“TSMC”\)'
            ),
        ),
    ),
    QUICKLOGIC: (
        DisclosureRule(
            ("GlobalFoundries", TSMC.name),
            "One of two primary wafer fabricators for commercial products", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r'For our commercial products, we outsource wafer fabrication primarily to '
                r'GlobalFoundries and Taiwan Semiconductor Manufacturing Company Limited \("TSMC"\)'
            ),
        ),
    ),
    IMPINJ: (
        DisclosureRule(
            (TSMC.name,),
            "Endpoint IC wafer manufacturing, primarily in Taiwan", FOUNDRY_CHANNEL,
            disclosure_pattern(
                r'Taiwan Semiconductor Manufacturing Company Limited, or TSMC, manufactures our endpoint '
                r'IC wafers primarily in Taiwan and has been our supplier since 2003'
            ),
        ),
    ),
    SOUTHWEST: (
        DisclosureRule(
            (BOEING.name,), "Sole manufacturer of Southwest's aircraft fleet", AIRCRAFT_CHANNEL,
            disclosure_pattern(r"The Company is currently dependent on Boeing as the sole manufacturer of the Company['’]s aircraft"),
        ),
    ),
    COKE_CONSOLIDATED: (
        DisclosureRule(
            (COCA_COLA.name,), "Sole source for Coca-Cola products or the concentrates and syrups used to make them",
            BEVERAGE_CHANNEL,
            disclosure_pattern(
                r"Approximately [0-9]{1,3}% of the Company['’]s total bottle/can sales volume to retail customers "
                r"consists of products of The Coca[-‑]Cola Company, which is the sole supplier of these products "
                r"or of the concentrates or syrups required to manufacture these products"
            ),
        ),
    ),
    KINIKSA: (
        DisclosureRule(
            (REGENERON.name,), "Sole source for ARCALYST drug substance pending qualification of Samsung",
            PHARMA_CHANNEL,
            disclosure_pattern(
                r"Regeneron is currently our sole source manufacturer of ARCALYST drug substance "
                r"and will remain so until we qualify Samsung as a replacement CDMO"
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


def extract_dependencies(
    issuer: Issuer, content: str, *, fiscal_year: int | None = None,
) -> list[ReportedDependency]:
    dependencies = []
    for rule in _RULES.get(issuer, ()):
        for match in rule.pattern.finditer(content):
            fields = match.groupdict()
            disclosed_year = fields.get("fiscal_year")
            if disclosed_year is not None and int(disclosed_year) != fiscal_year:
                continue

            previous = content[max(0, match.start() - 700):match.start()]
            prefix = _SENTENCE_START.split(previous)[-1]
            suffix = content[match.end():match.end() + 40]
            if _UNCERTAIN.search(prefix) or _OTHER_RECIPIENT.match(suffix):
                continue

            line = 1 + content.count("\n", 0, match.start())
            scope = rule.scope.format_map(fields)
            qualification = None
            if rule.qualifier and (limit := rule.qualifier.search(content)):
                qualification = SourceSpan(limit.start(), limit.end(), 1 + content.count("\n", 0, limit.start()))
            dependencies.extend(
                ReportedDependency(
                    issuer.name, supplier, scope, rule.channel, match.start(), match.end(), line, qualification,
                )
                for supplier in rule.suppliers
            )
            break
    return dependencies
