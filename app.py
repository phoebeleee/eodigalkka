import logging
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from core.places import PlaceLookupError, search_places


FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
logger = logging.getLogger(__name__)

app = FastAPI(title="어디갈까")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html", media_type="text/html")


@app.get("/api/ping")
def ping() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/places", response_model=dict[str, list[dict[str, str]]])
def places(
    region: Literal["11", "26", "28", "41", "50", "51"],
    category: Literal["12", "14", "39"],
) -> dict[str, list[dict[str, str]]] | JSONResponse:
    try:
        return {"items": search_places(region, category)}
    except PlaceLookupError as error:
        logger.warning("Place lookup failed: %s", error)
        return JSONResponse(
            status_code=502,
            content={
                "items": [],
                "error": "장소 정보를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
            },
        )
