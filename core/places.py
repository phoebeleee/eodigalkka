import json
import os
import re
from http.client import HTTPException
from typing import Literal
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import urlopen


TOUR_API_URL = "https://apis.data.go.kr/B551011/KorService2/areaBasedList2"
PLACE_LIMIT = 10
ACCURACY_CANDIDATE_LIMIT = 60
PlaceSort = Literal["accuracy", "updated"]
REGION_PREFIXES = {"11": "서울", "26": "부산", "28": "인천", "41": "경기", "50": "제주", "51": "강원"}
ADDRESS_NUMBER = re.compile(r"\b[0-9]+(?:-[0-9]+)?(?=\s|\(|$)")


class PlaceLookupError(Exception):
    pass


def search_places(region: str, category: str, sort: PlaceSort = "accuracy") -> list[dict[str, str]]:
    service_key = os.environ.get("TOUR_API_KEY", "").strip()
    if not service_key:
        raise PlaceLookupError("TOUR_API_KEY is missing")

    query = urlencode({
        "serviceKey": unquote(service_key),
        "MobileOS": "WEB",
        "MobileApp": "Eodigalkka",
        "_type": "json",
        "lDongRegnCd": region,
        "contentTypeId": category,
        "arrange": "C",
        "numOfRows": ACCURACY_CANDIDATE_LIMIT if sort == "accuracy" else PLACE_LIMIT,
    })
    try:
        with urlopen(f"{TOUR_API_URL}?{query}", timeout=8) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise PlaceLookupError(f"TourAPI returned HTTP {error.code}") from None
    except (OSError, HTTPException):
        raise PlaceLookupError("TourAPI connection failed") from None
    except ValueError:
        raise PlaceLookupError("TourAPI returned a non-JSON response") from None

    return parse_places(payload, region, category, sort)


def parse_places(payload: dict, region: str, category: str, sort: PlaceSort) -> list[dict[str, str]]:
    try:
        response = payload["response"]
        if response["header"]["resultCode"] not in ("0000", "00", 0):
            raise PlaceLookupError("TourAPI reported a lookup error")

        body = response["body"]
        if int(body["totalCount"]) == 0:
            return []

        items = body["items"]["item"]
        if not isinstance(items, list) or not items:
            raise PlaceLookupError("TourAPI returned an invalid place list")

        candidates = []
        for item in items:
            place_id = item["contentid"]
            name = item["title"]
            address = item.get("addr1") or ""
            if not (
                isinstance(place_id, (str, int))
                and isinstance(name, str)
                and isinstance(address, str)
            ):
                raise PlaceLookupError("TourAPI returned invalid place fields")
            place = {"id": str(place_id), "name": name, "address": address}
            score = (
                str(item.get("contenttypeid")) == category,
                address.lstrip().startswith(REGION_PREFIXES[region]),
                bool(ADDRESS_NUMBER.search(address)),
                bool(address.strip()),
            )
            candidates.append((score, place))
        if sort == "accuracy":
            candidates.sort(key=lambda candidate: candidate[0], reverse=True)
        return [place for _, place in candidates[:PLACE_LIMIT]]
    except (KeyError, TypeError, ValueError):
        raise PlaceLookupError("TourAPI returned an unexpected response") from None
