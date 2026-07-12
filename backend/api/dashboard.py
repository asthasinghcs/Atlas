from datetime import date
import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.dependencies import get_db

from reporting.entity_intelligence import build_entity_intelligence
from reporting.insight_generator import generate_insights
from reporting.executive_brief import generate_executive_brief
from reporting.dashboard_builder import build_dashboard
from reporting.growth_detector import detect_growth
from reporting.theme_detector import detect_themes
from trend_engine.trend_detector import detect_trends


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"]
)


@router.get("/")
def dashboard(
    db: Session = Depends(get_db)
):

    overall_start = time.perf_counter()

    t = time.perf_counter()

    rankings = build_entity_intelligence(db)

    print(
        f"[PROFILE] build_entity_intelligence : "
        f"{time.perf_counter() - t:.2f}s"
    )

    t = time.perf_counter()

    top_entities = []

    for index, entity in enumerate(rankings[:10], start=1):

        item = dict(entity)

        item["rank"] = index

        top_entities.append(item)

    print(
        f"[PROFILE] top_entities             : "
        f"{time.perf_counter() - t:.2f}s"
    )

    t = time.perf_counter()

    growth = detect_growth(db)

    print(
        f"[PROFILE] detect_growth           : "
        f"{time.perf_counter() - t:.2f}s"
    )

    t = time.perf_counter()

    themes = detect_themes(db)

    print(
        f"[PROFILE] detect_themes           : "
        f"{time.perf_counter() - t:.2f}s"
    )

    t = time.perf_counter()

    try:

        trends = detect_trends(
            db,
            date.today()
        )

    except Exception:

        trends = []

    print(
        f"[PROFILE] detect_trends           : "
        f"{time.perf_counter() - t:.2f}s"
    )

    t = time.perf_counter()

    insights = generate_insights(
        rankings,
        growth,
        trends,
        themes
    )

    print(
        f"[PROFILE] generate_insights       : "
        f"{time.perf_counter() - t:.2f}s"
    )

    t = time.perf_counter()

    executive_brief = generate_executive_brief(
        rankings,
        growth,
        trends,
        themes
    )

    print(
        f"[PROFILE] executive_brief         : "
        f"{time.perf_counter() - t:.2f}s"
    )

    t = time.perf_counter()

    dashboard_data = build_dashboard(
        db=db,
        top_entities=top_entities,
        insights=insights,
        executive_brief=executive_brief,
        growth=growth,
        trends=trends,
        themes=themes
    )

    print(
        f"[PROFILE] build_dashboard         : "
        f"{time.perf_counter() - t:.2f}s"
    )

    print(
        f"\n========== DASHBOARD PROFILE =========="
    )

    print(
        f"TOTAL : "
        f"{time.perf_counter() - overall_start:.2f}s"
    )

    print(
        "=======================================\n"
    )

    return dashboard_data