"""Export the reviewed, public Atlas v4 research records for the read-only demo."""
from argparse import ArgumentParser
import json
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from db.session import SessionLocal
from research.discovery import discover
from research.read import list_cases, read_case

PUBLIC_REVISIONS = {
    "edgar-beverages-2025": 1,
    "edgar-biopharma-2025": 1,
    "edgar-commercial-aircraft-2025": 3,
    "edgar-euv-2025": 1,
    "edgar-wafer-foundry-2025": 1,
    "euv-optics-dependency": 2,
}
PUBLIC_HOSTS = {"ourbrand.asml.com", "pr.tsmc.com", "www.faa.gov", "www.sec.gov"}


def snapshot(db: Session) -> dict:
    cases = list_cases(db)
    if {case.slug: case.version for case in cases} != PUBLIC_REVISIONS:
        raise ValueError("The demo export requires the reviewed v4 case set and revisions")
    records = {"/research/": [case.model_dump(mode="json") for case in cases]}
    for case in cases:
        route = f"/research/{case.slug}"
        for version in range(1, case.version + 1):
            record = read_case(db, case.slug, version)
            if record is None or any(
                urlsplit(str(evidence.url)).scheme != "https"
                or urlsplit(str(evidence.url)).hostname not in PUBLIC_HOSTS
                for dependency in record.dependencies
                for evidence in dependency.evidence
            ):
                raise ValueError(f"Unexpected or unpublished citation in {case.slug} revision {version}")
            data = record.model_dump(mode="json")
            records[f"{route}?version={version}"] = data
            if version == case.version:
                records[route] = data
    discovery = discover(db)
    discovery.signals = [signal for signal in discovery.signals if signal.kind != "challenge"]
    records["/research/discovery/"] = discovery.model_dump(mode="json")
    return records


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with SessionLocal() as db:
        records = snapshot(db)
    args.output.write_text(json.dumps(records, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
