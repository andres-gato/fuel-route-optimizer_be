from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from routes.models import FuelStation
from routes.services.geocoding import Coordinates
from routes.services.routing import RouteResult


@override_settings(SECRET_KEY="test-secret-key-for-tests")
class RouteAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("route")

        FuelStation.objects.create(
            opis_id=2001,
            name="Route Stop",
            address="US-1",
            city="Testville",
            state="AZ",
            rack_id=1,
            price=Decimal("3.00"),
            latitude=35.0,
            longitude=-108.25,
            geocode_source=FuelStation.GeocodeSource.ADDRESS,
        )

        self.route_result = RouteResult(
            start=Coordinates(34.05, -118.24),
            end=Coordinates(33.45, -112.07),
            geometry={
                "type": "LineString",
                "coordinates": [[-118.24, 34.05], [-112.07, 33.45]],
            },
            distance_miles=350.0,
            duration_seconds=18000,
        )

    @patch("routes.views.RoutingService")
    @patch("routes.views.FuelOptimizer")
    def test_route_endpoint_returns_route_and_fuel_plan(self, mock_optimizer_cls, mock_routing_cls):
        mock_routing = mock_routing_cls.return_value
        mock_routing.plan_route.return_value = self.route_result

        mock_plan = MagicMock()
        mock_plan.as_dict.return_value = {
            "fuel_stops": [
                {
                    "station": {"name": "Route Stop", "price": 3.0},
                    "miles_from_start": 200.0,
                    "gallons": 20.0,
                    "cost": 60.0,
                }
            ],
            "summary": {
                "total_gallons": 35.0,
                "total_fuel_cost": 105.0,
                "mpg": 10,
                "num_stops": 0,
            },
        }
        mock_optimizer_cls.return_value.plan.return_value = mock_plan

        response = self.client.post(
            self.url,
            {"start": "Los Angeles, CA", "finish": "Phoenix, AZ"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["start"], "Los Angeles, CA")
        self.assertEqual(response.data["finish"], "Phoenix, AZ")
        self.assertEqual(response.data["route"]["geometry"]["type"], "LineString")
        self.assertEqual(len(response.data["fuel_stops"]), 1)
        self.assertEqual(response.data["summary"]["distance_miles"], 350.0)
        self.assertEqual(response.data["summary"]["total_fuel_cost"], 105.0)
        mock_routing.geocoder.save_cache.assert_called_once()

    def test_route_endpoint_validates_input(self):
        response = self.client.post(self.url, {"start": "", "finish": "Phoenix, AZ"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("routes.views.RoutingService")
    def test_route_endpoint_handles_geocoding_errors(self, mock_routing_cls):
        from routes.exceptions import GeocodingError

        mock_routing_cls.return_value.plan_route.side_effect = GeocodingError("Could not geocode location")

        response = self.client.post(
            self.url,
            {"start": "Invalid", "finish": "Phoenix, AZ"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
