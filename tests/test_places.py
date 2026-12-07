import json
from http.client import IncompleteRead
from unittest import TestCase
from unittest.mock import patch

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
