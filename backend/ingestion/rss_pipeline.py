from sqlalchemy.orm import Session

from ingestion.rss_ingestor import fetch_rss_feed

from extraction.entity_extractor import extract_entities

from models.document import Document
from models.entity import Entity
from models.document_entity import DocumentEntity


def ingest_feed(
    source,
    db: Session
):

    articles_seen = 0
    documents_created = 0
    documents_skipped = 0

    articles = fetch_rss_feed(
        source["rss"]
    )

    for article in articles:

        articles_seen += 1

        existing_document = (
            db.query(Document)
            .filter(
                Document.url == article["url"]
            )
            .first()
        )

        if existing_document:

            documents_skipped += 1
            continue

        document = Document(

            title=article["title"],

            content=article["content"],

            source=source["name"],

            source_type=source["category"],

            url=article["url"]

        )

        db.add(document)

        db.flush()

        documents_created += 1

        entities = extract_entities(
            article["content"]
        )

        for item in entities:

            existing_entity = (
                db.query(Entity)
                .filter(
                    Entity.name == item["name"]
                )
                .first()
            )

            if existing_entity is None:

                existing_entity = Entity(

                    name=item["name"],

                    entity_type=item["entity_type"]

                )

                db.add(existing_entity)

                db.flush()

            existing_link = (
                db.query(DocumentEntity)
                .filter(
                    DocumentEntity.document_id == document.id,
                    DocumentEntity.entity_id == existing_entity.id
                )
                .first()
            )

            if existing_link is None:

                db.add(

                    DocumentEntity(

                        document_id=document.id,

                        entity_id=existing_entity.id

                    )

                )

        db.commit()

    print(
        f"Seen={articles_seen} "
        f"Created={documents_created} "
        f"Skipped={documents_skipped}"
    )