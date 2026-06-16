import math
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import QuerySet

from routes.constants import FUEL_SEARCH_RADIUS_MILES, MPG, REFUEL_AT_MILES
from routes.exceptions import RoutingError
from routes.models import FuelStation
from routes.services.geometry import haversine_miles, point_at_distance, polyline_length_miles
from routes.services.routing import RouteResult


@dataclass(frozen=True)
class FuelStop:
    station: FuelStation
    miles_from_start: float
    gallons: float
    cost: Decimal
    latitude: float
    longitude: float

    def as_dict(self) -> dict:
        return {
            "station": {
                "opis_id": self.station.opis_id,
                "name": self.station.name,
                "address": self.station.address,
                "city": self.station.city,
                "state": self.station.state,
                "price": float(self.station.price),
            },
            "location": {
                "latitude": round(self.latitude, 6),
                "longitude": round(self.longitude, 6),
            },
            "miles_from_start": round(self.miles_from_start, 2),
            "gallons": round(self.gallons, 2),
            "cost": round(float(self.cost), 2),
        }


@dataclass(frozen=True)
class FuelPlan:
    fuel_stops: list[FuelStop]
    total_distance_miles: float
    total_gallons: float
    total_fuel_cost: Decimal
    mpg: int

    def as_dict(self) -> dict:
        return {
            "fuel_stops": [stop.as_dict() for stop in self.fuel_stops],
            "summary": {
                "total_distance_miles": round(self.total_distance_miles, 2),
                "total_gallons": round(self.total_gallons, 2),
                "total_fuel_cost": round(float(self.total_fuel_cost), 2),
                "mpg": self.mpg,
                "num_stops": len(self.fuel_stops),
            },
        }


class FuelOptimizer:
    def __init__(
        self,
        refuel_at_miles: float = REFUEL_AT_MILES,
        search_radius_miles: float = FUEL_SEARCH_RADIUS_MILES,
        mpg: int = MPG,
    ):
        self.refuel_at_miles = refuel_at_miles
        self.search_radius_miles = search_radius_miles
        self.mpg = mpg

    def plan(self, route: RouteResult) -> FuelPlan:
        coordinates = route.geometry.get("coordinates", [])
        if not coordinates:
            raise RoutingError("Route geometry is missing coordinates.")

        fuel_stops: list[FuelStop] = []
        total_distance = route.distance_miles
        geometry_length = polyline_length_miles(coordinates)
        last_fuel_mile = 0.0
        target_mile = self.refuel_at_miles

        while target_mile < total_distance:
            geometry_mile = (
                (target_mile / total_distance) * geometry_length
                if geometry_length > 0
                else 0.0
            )
            latitude, longitude = point_at_distance(coordinates, geometry_mile)
            station = self._find_cheapest_station(latitude, longitude)
            segment_miles = target_mile - last_fuel_mile
            gallons = segment_miles / self.mpg
            cost = Decimal(str(gallons)) * station.price

            fuel_stops.append(
                FuelStop(
                    station=station,
                    miles_from_start=target_mile,
                    gallons=gallons,
                    cost=cost,
                    latitude=station.latitude,
                    longitude=station.longitude,
                )
            )
            last_fuel_mile = target_mile
            target_mile += self.refuel_at_miles

        total_gallons = total_distance / self.mpg
        total_fuel_cost = sum((stop.cost for stop in fuel_stops), Decimal("0"))

        remaining_miles = total_distance - last_fuel_mile
        if remaining_miles > 0:
            if fuel_stops:
                last_price = fuel_stops[-1].station.price
                total_fuel_cost += Decimal(str(remaining_miles / self.mpg)) * last_price
            else:
                midpoint_mile = (total_distance / 2 / total_distance) * geometry_length
                midpoint_lat, midpoint_lng = point_at_distance(coordinates, midpoint_mile)
                station = self._find_cheapest_station(midpoint_lat, midpoint_lng)
                total_fuel_cost = Decimal(str(total_gallons)) * station.price

        return FuelPlan(
            fuel_stops=fuel_stops,
            total_distance_miles=total_distance,
            total_gallons=total_gallons,
            total_fuel_cost=total_fuel_cost,
            mpg=self.mpg,
        )

    def _find_cheapest_station(self, latitude: float, longitude: float) -> FuelStation:
        for radius in (self.search_radius_miles, self.search_radius_miles * 2):
            station = self._find_cheapest_within_radius(latitude, longitude, radius)
            if station is not None:
                return station

        raise RoutingError(
            f"No fuel stations found within {self.search_radius_miles * 2:.0f} miles of "
            f"({latitude:.4f}, {longitude:.4f}). "
            f"{self._import_hint()}"
        )

    def _import_hint(self) -> str:
        total = FuelStation.objects.filter(latitude__isnull=False).count()
        if total < 1000:
            return (
                f"Only {total} geocoded stations are loaded. "
                "Run: python manage.py import_fuel_prices --clear"
            )
        return "Try importing more fuel stations or widening the search radius."

    def _find_cheapest_within_radius(
        self,
        latitude: float,
        longitude: float,
        radius_miles: float,
    ) -> FuelStation | None:
        best_station = None

        for station in self._stations_near(latitude, longitude, radius_miles):
            distance = haversine_miles(latitude, longitude, station.latitude, station.longitude)
            if distance > radius_miles:
                continue
            if best_station is None or station.price < best_station.price:
                best_station = station

        return best_station

    def _stations_near(
        self,
        latitude: float,
        longitude: float,
        radius_miles: float,
    ) -> QuerySet[FuelStation]:
        lat_delta = radius_miles / 69.0
        lng_delta = radius_miles / max(abs(math.cos(math.radians(latitude))), 0.1)

        return FuelStation.objects.filter(
            latitude__isnull=False,
            longitude__isnull=False,
            latitude__gte=latitude - lat_delta,
            latitude__lte=latitude + lat_delta,
            longitude__gte=longitude - lng_delta,
            longitude__lte=longitude + lng_delta,
        )
