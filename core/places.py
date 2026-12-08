import json
import os
import re
from http.client import HTTPException
from typing import Literal
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import urlopen

from core.visitors import VisitPeriod, visitor_count


TOUR_API_URL = "https://apis.data.go.kr/B551011/KorService2/areaBasedList2"
PLACE_LIMIT = 10
ACCURACY_CANDIDATE_LIMIT = 60
VISITOR_CANDIDATE_LIMIT = 1000
PlaceSort = Literal["visitors", "accuracy", "updated"]
REGION_PREFIXES = {"11": "서울", "26": "부산", "28": "인천", "41": "경기", "50": "제주", "51": "강원"}
ADDRESS_NUMBER = re.compile(r"\b[0-9]+(?:-[0-9]+)?(?=\s|\(|$)")


class PlaceLookupError(Exception):
    pass


def search_places(
    region: str, category: str, sort: PlaceSort = "accuracy", visit_period: VisitPeriod = "year",
) -> list[dict[str, str]]:
    service_key = os.environ.get("TOUR_API_KEY", "").strip()
    if not service_key:
        raise PlaceLookupError("TOUR_API_KEY is missing")

    candidate_limit = ACCURACY_CANDIDATE_LIMIT
    if sort == "updated":
        candidate_limit = PLACE_LIMIT
    elif sort == "visitors" and category != "39":
        candidate_limit = VISITOR_CANDIDATE_LIMIT

    query = urlencode({
        "serviceKey": unquote(service_key),
        "MobileOS": "WEB",
        "MobileApp": "Eodigalkka",
        "_type": "json",
        "lDongRegnCd": region,
        "contentTypeId": category,
        "arrange": "C",
        "numOfRows": candidate_limit,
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

    return parse_places(payload, region, category, sort, visit_period)


def parse_places(
    payload: dict, region: str, category: str, sort: PlaceSort, visit_period: VisitPeriod,
) -> list[dict[str, str]]:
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
        if sort == "updated":
            return [place for _, place in candidates[:PLACE_LIMIT]]

        accurate = sorted(candidates[:ACCURACY_CANDIDATE_LIMIT], key=lambda item: item[0], reverse=True)
        places = [place for _, place in accurate]
        if sort == "visitors":
            counted = []
            for score, place in candidates:
                count = visitor_count(region, place, visit_period)
                if count is not None:
                    counted.append((count, score, place))
            counted.sort(key=lambda item: (item[0], item[1]), reverse=True)
            ranked = [place for _, _, place in counted]
            ranked_ids = {place["id"] for place in ranked}
            places = ranked + [place for place in places if place["id"] not in ranked_ids]
        return places[:PLACE_LIMIT]
    except (KeyError, TypeError, ValueError):
        raise PlaceLookupError("TourAPI returned an unexpected response") from None
