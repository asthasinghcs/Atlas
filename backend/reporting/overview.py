from datetime import datetime, timezone

from sqlalchemy.orm import Session

from reporting.entity_intelligence import build_entity_intelligence
from reporting.executive_brief import generate_executive_brief
from reporting.growth_detector import detect_growth
from reporting.insight_generator import generate_insights
from reporting.theme_detector import detect_themes
from trend_engine.trend_detector import detect_trends


def build_overview(db: Session) -> dict:
    rankings = build_entity_intelligence(db)
    growth = detect_growth(db)
    themes = detect_themes(db)
    trends = detect_trends(db, datetime.now(timezone.utc).date())
    return {
        "top_entities": [
            {**entity, "rank": index} for index, entity in enumerate(rankings[:10], start=1)
        ],
        "insights": generate_insights(rankings, growth, trends, themes),
        "executive_brief": generate_executive_brief(rankings, growth, trends, themes),
        "growth": growth,
        "trends": trends,
        "themes": themes,
    }
