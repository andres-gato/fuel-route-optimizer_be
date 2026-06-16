from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from routes.exceptions import GeocodingError, RouteNotFoundError
from routes.services.geocoding import Coordinates
from routes.services.routing import RoutingService


class RoutingServiceTests(SimpleTestCase):
    @override_settings(ORS_API_KEY="test-key")
    def test_plan_route_returns_distance_and_geometry(self):
        geocoder = MagicMock()
        geocoder.geocode_location.side_effect = [
            Coordinates(34.0522, -118.2437),
            Coordinates(40.7128, -74.0060),
        ]

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "features": [
                {
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[-118.24, 34.05], [-74.01, 40.71]],
                    },
                    "properties": {
                        "summary": {
                            "distance": 4486540,
                            "duration": 147600,
                        }
                    },
                }
            ]
        }

        service = RoutingService(geocoder=geocoder)

        with patch("routes.services.routing.requests.post", return_value=mock_response):
            result = service.plan_route("Los Angeles, CA", "New York, NY")

        self.assertEqual(result.geometry["type"], "LineString")
        self.assertAlmostEqual(result.distance_miles, 4486540 / 1609.344, places=1)
        self.assertEqual(result.duration_seconds, 147600)
        geocoder.geocode_location.assert_any_call("Los Angeles, CA")
        geocoder.geocode_location.assert_any_call("New York, NY")

    @override_settings(ORS_API_KEY="")
    def test_geocode_location_requires_api_key(self):
        service = RoutingService()
        with self.assertRaises(GeocodingError):
            service.geocode_location("Los Angeles, CA")

    @override_settings(ORS_API_KEY="test-key")
    def test_get_route_raises_when_no_route_found(self):
        geocoder = MagicMock()
        service = RoutingService(geocoder=geocoder)
        start = Coordinates(34.05, -118.24)
        finish = Coordinates(40.71, -74.01)

        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.text = "Not found"

        with patch("routes.services.routing.requests.post", return_value=mock_response):
            with self.assertRaises(RouteNotFoundError):
                service.get_route(start, finish)
