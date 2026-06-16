from decimal import Decimal

from django.test import TestCase

from routes.models import FuelStation
from routes.services.fuel_optimizer import FuelOptimizer
from routes.services.geocoding import Coordinates
from routes.services.geometry import haversine_miles, point_at_distance
from routes.services.routing import RouteResult


class GeometryTests(TestCase):
    def test_haversine_miles_known_distance(self):
        # Rough LA to Phoenix distance is ~350+ miles
        miles = haversine_miles(34.05, -118.24, 33.45, -112.07)
        self.assertGreater(miles, 300)
        self.assertLess(miles, 450)

    def test_point_at_distance_interpolates(self):
        coordinates = [[-118.0, 34.0], [-117.0, 35.0]]
        lat, lng = point_at_distance(coordinates, 0)
        self.assertEqual(lat, 34.0)
        self.assertEqual(lng, -118.0)


class FuelOptimizerTests(TestCase):
    def setUp(self):
        FuelStation.objects.create(
            opis_id=1001,
            name="Cheap Stop",
            address="US-1",
            city="Cheapville",
            state="AZ",
            rack_id=1,
            price=Decimal("2.50"),
            latitude=35.0,
            longitude=-108.25,
            geocode_source=FuelStation.GeocodeSource.ADDRESS,
        )
        FuelStation.objects.create(
            opis_id=1002,
            name="Expensive Stop",
            address="US-2",
            city="Costly",
            state="AZ",
            rack_id=2,
            price=Decimal("4.50"),
            latitude=35.1,
            longitude=-101.5,
            geocode_source=FuelStation.GeocodeSource.ADDRESS,
        )

    def _build_route(self, distance_miles: float) -> RouteResult:
        # Long east-west segment used for distance interpolation in tests.
        coordinates = [[-115.0, 35.0], [-100.0, 35.0]]
        return RouteResult(
            start=Coordinates(35.0, -115.0),
            end=Coordinates(35.0, -100.0),
            geometry={"type": "LineString", "coordinates": coordinates},
            distance_miles=distance_miles,
            duration_seconds=3600,
        )

    def test_short_route_has_no_fuel_stops(self):
        optimizer = FuelOptimizer(refuel_at_miles=450, search_radius_miles=100)
        plan = optimizer.plan(self._build_route(200))

        self.assertEqual(len(plan.fuel_stops), 0)
        self.assertEqual(plan.total_gallons, 20)
        self.assertGreater(float(plan.total_fuel_cost), 0)

    def test_long_route_creates_fuel_stops(self):
        optimizer = FuelOptimizer(refuel_at_miles=450, search_radius_miles=100)
        plan = optimizer.plan(self._build_route(1000))

        self.assertEqual(len(plan.fuel_stops), 2)
        self.assertEqual(plan.fuel_stops[0].station.name, "Cheap Stop")
        self.assertGreater(float(plan.total_fuel_cost), 0)

    def test_point_at_distance_reaches_end_of_route(self):
        coordinates = [[-114.0, 35.0], [-113.0, 35.0]]
        lat, lng = point_at_distance(coordinates, 1000)
        self.assertEqual(lat, 35.0)
        self.assertEqual(lng, -113.0)
