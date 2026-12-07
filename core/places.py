import json
import os
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode
from urllib.request import urlopen


TOUR_API_URL = "https://apis.data.go.kr/B551011/KorService2/areaBasedList2"
PLACE_LIMIT = 10


class PlaceLookupError(Exception):
    pass


def search_places(region: str, category: str) -> list[dict[str, str]]:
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
        "numOfRows": PLACE_LIMIT,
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

    return parse_places(payload)


def parse_places(payload: dict) -> list[dict[str, str]]:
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

        places = []
        for item in items[:PLACE_LIMIT]:
            place_id = item["contentid"]
            name = item["title"]
            address = item.get("addr1") or ""
            if not (
                isinstance(place_id, (str, int))
                and isinstance(name, str)
                and isinstance(address, str)
            ):
                raise PlaceLookupError("TourAPI returned invalid place fields")
            places.append({"id": str(place_id), "name": name, "address": address})
        return places
    except (KeyError, TypeError, ValueError):
        raise PlaceLookupError("TourAPI returned an unexpected response") from None
