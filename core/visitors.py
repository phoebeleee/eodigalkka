import json
import re
from functools import cache
from pathlib import Path
from typing import Literal
from unicodedata import normalize


VisitPeriod = Literal["year", "q1", "q2", "q3", "q4"]
QUARTER_START = {"q1": 0, "q2": 3, "q3": 6, "q4": 9}
SOURCE_FILE = Path(__file__).with_name("visitor_stats.json")


def place_name(name: str) -> str:
    name = re.sub(r"\s*\[[^\[\]]+\]\s*$", "", normalize("NFKC", name))
    return "".join(name.split()).casefold()


@cache
def official_counts() -> dict:
    report = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    return {
        (region, row["district"].replace("특례시", "시"), place_name(row["name"])): row
        for region, rows in report["regions"].items()
        for row in rows
    }


def visitor_count(region: str, place: dict[str, str], period: VisitPeriod) -> int | None:
    address = place["address"].split()
    if len(address) < 2:
        return None
    district = address[1].replace("특례시", "시")
    row = official_counts().get((region, district, place_name(place["name"])))
    if row is None:
        return None
    if period == "year":
        return row["total"]

    start = QUARTER_START[period]
    months = row["monthly"][start:start + 3]
    if None in months:
        return None
    return sum(months)
