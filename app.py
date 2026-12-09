import logging
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core.places import PlaceLookupError, PlaceSort, search_places
from core.reasons import ReasonGenerationError, generate_reasons, reason_variants
from core.visitors import VisitPeriod, visitor_count


FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
logger = logging.getLogger(__name__)

app = FastAPI(title="어디갈까")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


class PlaceResult(BaseModel):
    id: str
    name: str
    address: str
    reason: str | None = None
    reasons: dict[str, str] | None = None
    visitors: int | None = None


class SearchResult(BaseModel):
    items: list[PlaceResult]
    notice: str | None = None


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html", media_type="text/html")


@app.get("/api/ping")
def ping() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/places", response_model=SearchResult)
def places(
    region: Literal["11", "26", "28", "41", "50", "51"],
    category: Literal["12", "14", "39"],
    tone: Literal["brief", "friendly"] = "brief",
    sort: PlaceSort = "accuracy",
    visit_period: VisitPeriod = "year",
) -> SearchResult | JSONResponse:
    try:
        found = search_places(region, category, sort, visit_period)
    except PlaceLookupError as error:
        logger.warning("Place lookup failed: %s", error)
        return JSONResponse(
            status_code=502,
            content={
                "items": [],
                "error": "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
            },
        )

    if not found:
        return SearchResult(items=[])

    try:
        reasons = generate_reasons(found, tone)
    except ReasonGenerationError as error:
        logger.warning("Reason generation failed: %s", error)
        reasons = {}

    items = []
    for place in found:
        base_reason = reasons.get(place["id"])
        variants = reason_variants(base_reason) if base_reason else None
        items.append(PlaceResult(
            **place,
            reason=variants[tone] if variants else None,
            reasons=variants,
            visitors=visitor_count(region, place, visit_period) if sort == "visitors" else None,
        ))
    notices = []
    if sort == "visitors" and all(place.visitors is None for place in items):
        notices.append("이 조건에 연결된 입장객 집계가 없어 정확도순으로 표시합니다.")
    if any(place.reason is None for place in items):
        notices.append("추천 이유를 불러오지 못한 장소가 있습니다.")
    return SearchResult(items=items, notice=" ".join(notices) or None)
