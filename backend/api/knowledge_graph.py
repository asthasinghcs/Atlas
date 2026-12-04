from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from db.dependencies import get_db
from reporting.graph_builder import build_knowledge_graph
from schemas.knowledge_graph import KnowledgeGraph

router = APIRouter(prefix="/knowledge-graph", tags=["Knowledge Graph"])


@router.get("/", response_model=KnowledgeGraph)
def knowledge_graph(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    return build_knowledge_graph(db, limit)
