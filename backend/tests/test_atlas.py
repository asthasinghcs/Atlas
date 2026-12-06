import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db.base import Base
from db.dependencies import get_db
from ingestion.documents import lock_document_writes, persist_document
from ingestion.rss_ingestor import fetch_rss_feed
from ingestion.rss_pipeline import ingest_feed
from main import app
from models import Document, DocumentEntity, Entity, TrendSnapshot
from research.import_case import import_case
from schemas.document import DocumentCreate
from schemas.research import ResearchImport
from trend_engine.snapshot_builder import build_daily_snapshot

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples" / "research"
FEED = {"rss": "https://publisher.example/feed", "name": "Publisher", "category": "News"}
TOKEN = "test-token-with-32-or-more-characters"
DOCUMENT = {
    "title": "A test document", "content": "Alpha and Beta",
    "source": "Publisher", "source_type": "News", "url": "https://publisher.example/article",
    "published_at": "2026-06-01T10:00:00+05:30",
}
NER = [{"name": "Alpha", "entity_type": "Organization"}, {"name": "Beta", "entity_type": "Organization"}]


def pilot(number):
    return ResearchImport.model_validate_json((EXAMPLES / f"euv-{number:02}.json").read_bytes())


class Tests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.execute(text("PRAGMA foreign_keys=ON"))
        self.engine = engine
        self.session = sessionmaker(bind=engine, autoflush=False)
        Base.metadata.create_all(engine)

        def database():
            with self.session() as db:
                yield db

        app.dependency_overrides[get_db] = database
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.client = TestClient(app, base_url="http://localhost")

    def test_write_routes_require_explicit_token(self):
        with patch.dict(os.environ, {"ATLAS_WRITE_TOKEN": ""}):
            for path, body in (("/documents/", DOCUMENT), ("/snapshot/", None), ("/cleanup/", None)):
                self.assertEqual(self.client.post(path, json=body).status_code, 403)
        with patch.dict(os.environ, {"ATLAS_WRITE_TOKEN": TOKEN}):
            self.assertEqual(self.client.post("/documents/", json=DOCUMENT).status_code, 401)
            self.assertEqual(self.client.post("/cleanup/").status_code, 401)

    def test_evidence_reviews_are_authenticated_and_revision_scoped(self):
        with self.session() as db:
            import_case(db, pilot(1))
            import_case(db, pilot(2))
        case = "/research/euv-optics-dependency"
        first = self.client.get(case, params={"version": 1}).json()
        latest = self.client.get(case).json()
        evidence = latest["dependencies"][0]["evidence"][0]
        endpoint = f"/research/evidence/{evidence['id']}/reviews"
        previous_id = first["dependencies"][0]["evidence"][0]["id"]
        payload = {"verdict": "challenge", "note": "This passage supports a narrower supplier relationship."}
        headers = {"Authorization": f"Bearer {TOKEN}"}
        with patch.dict(os.environ, {"ATLAS_WRITE_TOKEN": TOKEN}):
            self.assertEqual(self.client.post(endpoint, json=payload).status_code, 401)
            self.assertEqual(self.client.post(endpoint, json={**payload, "note": "  "}, headers=headers).status_code, 422)
            self.assertEqual(self.client.post("/research/evidence/99999/reviews", json=payload, headers=headers).status_code, 404)
            saved = self.client.post(endpoint, json=payload, headers=headers)
            self.assertEqual(saved.status_code, 200)
            self.assertEqual(self.client.post(endpoint, json=payload, headers=headers).json(), saved.json())
        self.assertEqual(self.client.get(endpoint).json(), [saved.json()])
        self.assertEqual(self.client.get(f"/research/evidence/{previous_id}/reviews").json(), [])
        self.assertEqual(self.client.get(case).json(), latest)
        signals = self.client.get("/research/discovery/").json()["signals"]
        challenge, = [signal for signal in signals if signal["kind"] == "challenge"]
        self.assertEqual(challenge["findings"][0]["revision"], 2)
        self.assertTrue(any(signal["kind"] == "change" for signal in signals))

    def test_untrusted_host_rejected(self):
        response = self.client.get("/", headers={"Host": "untrusted.example"})
        self.assertEqual(response.status_code, 400)

    def test_document_create_is_atomic_and_idempotent(self):
        headers = {"Authorization": f"Bearer {TOKEN}"}
        with patch.dict(os.environ, {"ATLAS_WRITE_TOKEN": TOKEN}), patch(
            "ingestion.documents.extract_entities", return_value=NER
        ) as extract:
            first = self.client.post("/documents/", json=DOCUMENT, headers=headers)
            second = self.client.post("/documents/", json=DOCUMENT, headers=headers)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.json()["id"], first.json()["id"])
        self.assertFalse(second.json()["created"])
        extract.assert_called_once()
        document = self.client.get(f"/documents/{first.json()['id']}").json()
        self.assertEqual(document["published_at"], "2026-06-01T04:30:00")
        self.assertIsNotNone(document["ingested_at"])

    def test_ingestion_retries_a_document_after_extraction_failure(self):
        article = DocumentCreate(**DOCUMENT)
        with self.session() as db, patch("ingestion.rss_pipeline.fetch_rss_feed", return_value=[article]):
            with patch("ingestion.documents.extract_entities", side_effect=RuntimeError("test failure")):
                with self.assertLogs("ingestion.rss_pipeline", level="ERROR"):
                    self.assertEqual(ingest_feed(FEED, db).failed, 1)
            with self.session() as read:
                self.assertEqual(read.scalar(select(func.count()).select_from(Document)), 0)
            with patch("ingestion.documents.extract_entities", return_value=NER):
                self.assertEqual(ingest_feed(FEED, db).created, 1)
                self.assertEqual(ingest_feed(FEED, db).skipped, 1)
        with self.session() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(DocumentEntity)), 2)

    def test_rss_fetch_reads_feed_only_and_captures_publication_time(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status_code = 200
        response.iter_content.return_value = [b"""<rss version="2.0"><channel>
            <title>Feed</title><item><title>Headline</title>
            <link>https://publisher.example/article</link>
            <description>&lt;p&gt;Alpha and Beta&lt;/p&gt;</description>
            <pubDate>Fri, 28 Aug 2026 13:02:15 GMT</pubDate>
            </item></channel></rss>"""]
        with patch("ingestion.rss_ingestor.requests.get", return_value=response) as get:
            results = fetch_rss_feed(FEED)
        get.assert_called_once()
        self.assertFalse(get.call_args.kwargs["allow_redirects"])
        self.assertEqual(str(results[0].url), "https://publisher.example/article")
        self.assertEqual(results[0].content, "Alpha and Beta")
        self.assertEqual(results[0].published_at.isoformat(), "2026-08-28T13:02:15+00:00")

    def test_graph_counts_distinct_documents_and_reports_work(self):
        with self.session.begin() as db, patch("ingestion.documents.extract_entities", return_value=NER):
            lock_document_writes(db)
            for suffix in ("article", "second-article"):
                persist_document(db, DocumentCreate(**{**DOCUMENT, "url": f"https://publisher.example/{suffix}"}))
        with self.session.begin() as db:
            edge = db.scalar(select(DocumentEntity))
            db.add(DocumentEntity(document_id=edge.document_id, entity_id=edge.entity_id))
        graph = self.client.get("/knowledge-graph/").json()
        self.assertEqual(len(graph["edges"]), 1)
        self.assertEqual(graph["edges"][0]["weight"], 2)
        self.assertEqual({node["frequency"] for node in graph["nodes"]}, {2})
        for path in ("/dashboard/", "/insights/", "/executive-brief/"):
            self.assertEqual(self.client.get(path).status_code, 200)

    def test_same_day_refresh_survives_an_additional_ingestion(self):
        with self.session() as db, patch("ingestion.documents.extract_entities", return_value=NER):
            for index in range(2):
                article = DocumentCreate(**{
                    **DOCUMENT, "url": f"https://publisher.example/{index}", "source": f"Publisher {index}",
                })
                with db.begin():
                    lock_document_writes(db)
                    persist_document(db, article)
                build_daily_snapshot(db)
            metrics = db.scalars(select(TrendSnapshot)).all()

        self.assertEqual(len(metrics), 2)
        self.assertEqual({(row.mentions, row.article_count, row.source_count) for row in metrics}, {(2, 2, 2)})

    def test_research_records_versions_and_citations(self):
        with self.session() as db:
            self.assertEqual(import_case(db, pilot(1)), 1)
            self.assertEqual(import_case(db, pilot(2)), 2)
            self.assertEqual(import_case(db, pilot(2)), 2)
        endpoint = "/research/euv-optics-dependency"
        result = self.client.get(endpoint).json()
        self.assertEqual(result["version"], 2)
        self.assertEqual([revision["version"] for revision in result["revisions"]], [2, 1])
        self.assertEqual([path["company"] for path in result["paths"]], ["ASML", "TSMC"])
        evidence = result["dependencies"][1]["evidence"][0]
        source = self.client.get(f"/documents/{evidence['document_id']}").json()
        self.assertIn(evidence["excerpt"], source["content"])
        self.assertEqual(result["dependencies"][1]["state"], "planned")
        older = self.client.get(endpoint, params={"version": 1}).json()
        self.assertEqual([path["company"] for path in older["paths"]], ["ASML"])
        self.assertEqual(self.client.get(endpoint, params={"version": 999}).status_code, 404)

    def test_contradictory_evidence_remains_visible_and_blocks_a_path(self):
        data = pilot(2).model_dump(mode="json")
        data["sources"].append({
            **data["sources"][1], "key": "test-contradiction",
            "title": "Synthetic test source", "url": "https://example.org/clarification",
            "content": "Test source contradicts the claim.",
            "published_at": "2026-09-08T00:00:00Z",
        })
        data["dependencies"][1]["evidence"].append({
            "source": "test-contradiction", "start": 0, "end": 34, "locator": "Test fixture",
            "stance": "contradicts", "note": "Synthetic evidence for the path exclusion test.",
        })
        with self.session() as db:
            import_case(db, ResearchImport.model_validate(data))
        result = self.client.get("/research/euv-optics-dependency").json()
        self.assertEqual([path["company"] for path in result["paths"]], ["ASML"])
        self.assertEqual(result["dependencies"][1]["status"], "contested")
        self.assertEqual(len(result["dependencies"][1]["evidence"]), 2)
        signals = self.client.get("/research/discovery/").json()["signals"]
        conflict, = [signal for signal in signals if signal["kind"] == "conflict"]
        cites = conflict["findings"][0]["dependency"]["evidence"]
        self.assertEqual({cite["stance"] for cite in cites}, {"supports", "contradicts"})
        for cite in cites:
            document = self.client.get(f"/documents/{cite['document_id']}").json()
            self.assertEqual(cite["excerpt"], document["content"][cite["excerpt_start"]:cite["excerpt_end"]])

    def test_invalid_evidence_span_is_rejected(self):
        data = pilot(1).model_dump(mode="json")
        data["dependencies"][0]["evidence"][0]["end"] = 5000
        with self.assertRaisesRegex(ValueError, "Invalid evidence span"):
            ResearchImport.model_validate(data)

    def test_paths_do_not_cross_unrelated_product_channels(self):
        data = pilot(2).model_dump(mode="json")
        data["dependencies"][1]["channel"] = "unrelated-product"
        with self.session() as db:
            import_case(db, ResearchImport.model_validate(data))
        result = self.client.get("/research/euv-optics-dependency").json()
        self.assertEqual([path["company"] for path in result["paths"]], ["ASML"])
        self.assertEqual(len(result["dependencies"]), 2)

    def test_source_updates_preserve_the_old_revision(self):
        original = pilot(1)
        changed = original.model_dump(mode="json")
        changed["sources"][0]["content"] += " Revised copy."
        with self.session() as db:
            self.assertEqual(import_case(db, original), 1)
            self.assertEqual(import_case(db, ResearchImport.model_validate(changed)), 2)
        endpoint = "/research/euv-optics-dependency"
        latest = self.client.get(endpoint).json()["dependencies"][0]["evidence"][0]
        earlier = self.client.get(endpoint, params={"version": 1}).json()["dependencies"][0]["evidence"][0]
        self.assertEqual(latest["url"], earlier["url"])
        self.assertNotEqual(latest["document_id"], earlier["document_id"])
        self.assertEqual(
            self.client.get(f"/documents/{earlier['document_id']}").json()["content"],
            original.sources[0].content,
        )

    def test_legacy_baseline_preserves_data(self):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        table_names = ("documents", "entities", "entity_metrics", "trend_snapshots", "document_entities")
        Base.metadata.create_all(engine, tables=[Base.metadata.tables[name] for name in table_names])
        with engine.begin() as connection:
            connection.execute(Entity.__table__.insert().values(name="Existing entity", entity_type="Organization"))
        config = Config(str(ROOT / "backend" / "alembic.ini"))
        with patch("db.database.engine", engine):
            command.upgrade(config, "head")
        self.assertIn("research_evidence", inspect(engine).get_table_names())
        with engine.connect() as connection:
            self.assertEqual(connection.scalar(select(Entity.name)), "Existing entity")


@unittest.skipUnless(os.getenv("ATLAS_TEST_POSTGRES_URL"), "PostgreSQL integration URL not configured")
class PostgreSQLTest(unittest.TestCase):
    def test_migrations_and_concurrent_document_retries(self):
        url = os.environ["ATLAS_TEST_POSTGRES_URL"]
        schema = f"atlas_test_{uuid4().hex}"
        admin = create_engine(url)
        self.addCleanup(admin.dispose)
        with admin.begin() as connection:
            connection.execute(text(f"CREATE SCHEMA {schema}"))
        try:
            engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
            try:
                config = Config(str(ROOT / "backend" / "alembic.ini"))
                with patch("db.database.engine", engine):
                    command.upgrade(config, "head")
                    command.check(config)

                sessions = sessionmaker(bind=engine)
                document = DocumentCreate(**DOCUMENT)

                def create():
                    with sessions.begin() as db:
                        lock_document_writes(db)
                        _, created = persist_document(db, document, extract=False)
                        return created

                with ThreadPoolExecutor(max_workers=4) as pool:
                    outcomes = list(pool.map(lambda _: create(), range(4)))
                self.assertEqual(outcomes.count(True), 1)
                with sessions() as db:
                    self.assertEqual(import_case(db, pilot(2)), 1)
            finally:
                engine.dispose()
        finally:
            with admin.begin() as connection:
                connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
