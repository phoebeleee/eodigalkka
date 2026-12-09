import json
from http.client import IncompleteRead
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from app import places
from core.visitors import visitor_count


class PlaceSearchTests(TestCase):
    def test_two_tones_share_one_recommendation(self) -> None:
        place = {"id": "1", "name": "경복궁", "address": "서울 종로구"}
        action = "궁궐 외관을 살펴보기"
        with patch("app.search_places", return_value=[place]):
            with patch("app.generate_reasons", return_value={"1": f"{action} 좋습니다."}) as model:
                item = places(region="11", category="12", tone="friendly").items[0]

        model.assert_called_once_with([place], "friendly")
        self.assertEqual(item.reasons["brief"], f"{action} 좋습니다.")
        self.assertEqual(item.reason, f"이곳에 들르실 때는 {action}를 추천해요.")
        self.assertEqual(item.reason, item.reasons["friendly"])
        self.assertGreater(len(item.reason), len(item.reasons["brief"]))

    def test_interrupted_tour_api_response_returns_controlled_error(self) -> None:
        with patch.dict("os.environ", {"TOUR_API_KEY": "test-key"}):
            with patch("core.places.urlopen", side_effect=IncompleteRead(b"partial body")):
                response = places(region="11", category="12")

        self.assertEqual(response.status_code, 502)
        payload = json.loads(response.body)
        self.assertEqual(payload["items"], [])
        self.assertIn("다시 시도", payload["error"])

    def test_sort_changes_candidates_before_the_model_receives_the_top_ten(self) -> None:
        records = [
            {"contentid": index, "contenttypeid": "12", "title": f"장소 {index}", "addr1": "서울 종로구"}
            for index in range(1, 13)
        ]
        records[-1]["addr1"] = "서울 종로구 북촌로 57"
        payload = {"response": {
            "header": {"resultCode": "0000"},
            "body": {"totalCount": len(records), "items": {"item": records}},
        }}

        cases = {"accuracy": ("60", "12"), "updated": ("10", "1")}
        for sort, (rows, first_id) in cases.items():
            with self.subTest(sort=sort), patch.dict("os.environ", {"TOUR_API_KEY": "test-key"}):
                with patch("core.places.urlopen", return_value=BytesIO(json.dumps(payload).encode())) as tour:
                    with patch("app.generate_reasons", return_value={}) as gemini:
                        result = places(region="11", category="12", sort=sort)

                params = parse_qs(urlsplit(tour.call_args.args[0]).query)
                self.assertEqual(params["arrange"], ["C"])
                self.assertEqual(params["numOfRows"], [rows])
                model_places, _ = gemini.call_args.args
                self.assertEqual(len(result.items), 10)
                self.assertEqual(result.items[0].id, first_id)
                self.assertEqual([place.id for place in result.items], [place["id"] for place in model_places])

    def test_visitors_rank_published_counts_and_preserve_unmatched_places(self) -> None:
        records = [
            {"contentid": 1, "contenttypeid": "12", "title": "경복궁", "addr1": "서울특별시 용산구 11"},
            {"contentid": 2, "contenttypeid": "12", "title": "덕수궁", "addr1": "서울특별시 중구 세종대로 99"},
            {"contentid": 3, "contenttypeid": "12", "title": "경복궁", "addr1": "서울특별시 종로구 사직로 161"},
        ]
        payload = {"response": {
            "header": {"resultCode": "0000"},
            "body": {"totalCount": len(records), "items": {"item": records}},
        }}
        with patch.dict("os.environ", {"TOUR_API_KEY": "test-key"}):
            with patch("core.places.urlopen", return_value=BytesIO(json.dumps(payload).encode())):
                with patch("app.generate_reasons", return_value={}) as gemini:
                    result = places(region="11", category="12", sort="visitors", visit_period="q1")

        self.assertEqual([place.id for place in result.items], ["3", "2", "1"])
        self.assertEqual(result.items[0].visitors, 521046 + 292608 + 450296)
        self.assertIsNone(result.items[-1].visitors)
        self.assertTrue(all("visitors" not in place for place in gemini.call_args.args[0]))
        self.assertEqual(visitor_count("11", {"name": "경복궁", "address": "서울 종로구"}, "year"), 6886650)
