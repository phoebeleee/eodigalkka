import json
import os
import re
from http.client import HTTPException
from pathlib import Path
from string import Template
from urllib.error import HTTPError
from urllib.request import Request, urlopen


MODEL = "gemini-3.5-flash-lite"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
PROMPT_FILE = Path(__file__).resolve().parents[1] / "prompts" / "reason.txt"
TONES = {
    "brief": "간결한 안내체",
    "friendly": "친근한 여행 가이드체",
}
ONE_SENTENCE = re.compile(r"[^.!?。！？\r\n]+[.!?。！？]")
BASE_ENDING = " 좋습니다."
REASONS_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "string"}, "reason": {"type": "string"}},
                "required": ["id", "reason"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["items"],
    "additionalProperties": False,
}


class ReasonGenerationError(Exception):
    pass


def reason_variants(reason: str) -> dict[str, str]:
    action = reason.removesuffix(BASE_ENDING)
    return {
        "brief": reason,
        "friendly": f"이곳에 들르실 때는 {action}를 추천해요.",
    }


def generate_reasons(places: list[dict[str, str]], tone: str) -> dict[str, str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ReasonGenerationError("GEMINI_API_KEY is missing")

    try:
        template = Template(PROMPT_FILE.read_text(encoding="utf-8"))
        prompt = template.substitute(tone=TONES[tone], places=json.dumps(places, ensure_ascii=False))
    except (OSError, ValueError, KeyError):
        raise ReasonGenerationError("The reason prompt could not be loaded") from None

    request = Request(
        GEMINI_URL,
        data=json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": REASONS_SCHEMA,
                "maxOutputTokens": 2048,
            },
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise ReasonGenerationError(f"Gemini returned HTTP {error.code}") from None
    except (OSError, HTTPException):
        raise ReasonGenerationError("Gemini connection failed") from None
    except ValueError:
        raise ReasonGenerationError("Gemini returned a non-JSON response") from None

    return parse_reasons(payload, {place["id"] for place in places})


def parse_reasons(payload: dict, place_ids: set[str]) -> dict[str, str]:
    try:
        candidate = payload["candidates"][0]
        if candidate["finishReason"] != "STOP":
            raise ReasonGenerationError("Gemini did not finish generating reasons")
        text = "".join(
            part["text"] for part in candidate["content"]["parts"] if not part.get("thought")
        )
        items = json.loads(text)["items"]
        if not isinstance(items, list):
            raise TypeError
    except (KeyError, IndexError, AttributeError, TypeError, ValueError):
        raise ReasonGenerationError("Gemini returned invalid reason JSON") from None

    reasons = {}
    seen_ids = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        place_id, reason = item.get("id"), item.get("reason")
        if not isinstance(place_id, str) or place_id not in place_ids:
            continue
        if place_id in seen_ids:
            reasons.pop(place_id, None)
            continue
        seen_ids.add(place_id)
        if isinstance(reason, str):
            reason = reason.strip()
            if len(reason) <= 95 and reason.endswith("기" + BASE_ENDING) and ONE_SENTENCE.fullmatch(reason):
                reasons[place_id] = reason
    return reasons
