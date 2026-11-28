import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from services.aqi_service import _category, _hourly_preview


class TestAeroGuardApp(unittest.TestCase):
    def setUp(self):
        self.database_directory = tempfile.TemporaryDirectory()

        class TestConfig:
            TESTING = True
            GEMINI_API_KEY = ""
            GEMINI_MODEL = "test-model"
            AQI_API_KEY = ""
            DATABASE_ENABLED = False
            DATABASE_PATH = str(Path(self.database_directory.name) / "test.db")
            DEBUG = False
            PORT = 5000

        self.client = create_app(TestConfig).test_client()

    def tearDown(self):
        self.database_directory.cleanup()

    def test_health_reports_without_api_key(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json["gemini_configured"])

    def test_dashboard_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Air around you", response.data)

    def test_feature_routes_render_separate_pages(self):
        routes = {
            "/planner": b"Daily planner",
            "/home-air": b"Simple indoor air habits",
            "/impact": b"Impact simulator",
            "/community": b"Neighborhood board",
            "/assistant": b"Ask AeroGuard",
        }
        for route, expected in routes.items():
            with self.subTest(route=route):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected, response.data)
                self.assertIn(b"href=\"/community\"", response.data)

    def test_air_quality_requires_location(self):
        response = self.client.get("/api/air-quality")
        self.assertEqual(response.status_code, 400)

    @patch("app.get_air_quality", return_value={"location": "Sample", "aqi": 42, "pm25": 4, "pm10": 8, "category": "Good", "source": "Test"})
    def test_advice_has_local_fallback_without_gemini(self, get_air_quality):
        response = self.client.post("/api/advice", json={
            "location": "Sample", "commute": "Public transit", "outdoor_time": "Morning", "household": ["Children"]
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("Today's reading", response.json["advice"])
        get_air_quality.assert_called_once()

    @patch("app.get_air_quality", return_value={
        "location": "Sample", "aqi": 42, "pm25": 4, "pm10": 8, "category": "Good", "source": "Test",
        "hourly": [{"time": "18:00", "aqi": 20}],
    })
    def test_local_plan_frames_forecast_as_optional_timing(self, get_air_quality):
        response = self.client.post("/api/advice", json={
            "location": "Sample", "commute": "Public transit", "outdoor_time": "Early morning", "household": []
        })
        self.assertIn("If you can shift your usual early morning outdoor time", response.json["advice"])
        self.assertIn("18:00 (AQI 20)", response.json["advice"])

    def test_chat_rejects_empty_question(self):
        response = self.client.post("/api/chat", json={"message": "   "})
        self.assertEqual(response.status_code, 400)

    def test_impact_explanation_falls_back_without_gemini(self):
        response = self.client.post("/api/impact-explanation", json={
            "co2_kg": 12.5, "money_inr": 600, "pm25_grams": 1.2,
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("not a change to measured AQI", response.json["explanation"])

    def test_impact_explanation_rejects_invalid_values(self):
        response = self.client.post("/api/impact-explanation", json={
            "co2_kg": -1, "money_inr": 600, "pm25_grams": 1.2,
        })
        self.assertEqual(response.status_code, 400)

    def test_community_posts_are_city_scoped_and_pledgeable(self):
        created = self.client.post("/api/community", json={
            "city": "Sample City", "kind": "pledge", "author": "Neighbor", "message": "Car-free Sunday"
        })
        self.assertEqual(created.status_code, 201)
        post_id = created.json["post"]["id"]

        visible = self.client.get("/api/community?city=sample%20city")
        hidden = self.client.get("/api/community?city=Other%20City")
        self.assertEqual(len(visible.json["posts"]), 1)
        self.assertEqual(hidden.json["posts"], [])

        pledged = self.client.post(f"/api/community/{post_id}/pledge", json={})
        self.assertEqual(pledged.status_code, 200)
        refreshed = self.client.get("/api/community?city=Sample%20City")
        self.assertEqual(refreshed.json["posts"][0]["pledge_count"], 1)

    def test_community_rejects_invalid_kind(self):
        response = self.client.post("/api/community", json={
            "city": "Sample City", "kind": "other", "message": "Test"
        })
        self.assertEqual(response.status_code, 400)

    def test_aqi_categories(self):
        self.assertEqual(_category(35), "Good")
        self.assertEqual(_category(120), "Unhealthy for sensitive groups")
        self.assertEqual(_category(320), "Hazardous")

    def test_hourly_preview_returns_lowest_upcoming_readings(self):
        preview = _hourly_preview(
            {"time": ["2026-11-28T10:00", "2026-11-28T11:00", "2026-11-28T12:00", "2026-11-28T13:00"], "us_aqi": [55, 20, 35, 10]},
            "2026-11-28T10:00",
        )
        self.assertEqual(preview, [
            {"time": "13:00", "aqi": 10.0},
            {"time": "11:00", "aqi": 20.0},
            {"time": "12:00", "aqi": 35.0},
        ])


if __name__ == "__main__":
    unittest.main()