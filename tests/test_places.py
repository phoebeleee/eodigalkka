import json
from http.client import IncompleteRead
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from app import places


class PlaceSearchTests(TestCase):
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
