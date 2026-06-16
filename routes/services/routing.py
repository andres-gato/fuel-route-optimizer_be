from dataclasses import dataclass

import requests
from django.conf import settings

from routes.exceptions import ExternalServiceError, GeocodingError, RouteNotFoundError
from routes.services.geocoding import Coordinates, GeocodingService

METERS_PER_MILE = 1609.344


@dataclass(frozen=True)
class RouteResult:
    start: Coordinates
    end: Coordinates
    geometry: dict
    distance_miles: float
    duration_seconds: float

    @property
    def duration_hours(self) -> float:
        return self.duration_seconds / 3600

    def as_geojson_feature(self) -> dict:
        return {
            "type": "Feature",
            "geometry": self.geometry,
            "properties": {
                "distance_miles": round(self.distance_miles, 2),
                "duration_seconds": round(self.duration_seconds),
                "duration_hours": round(self.duration_hours, 2),
            },
        }


class RoutingService:
    DIRECTIONS_URL = "https://api.openrouteservice.org/v2/directions/driving-car/geojson"

    def __init__(self, geocoder: GeocodingService | None = None):
        self.geocoder = geocoder or GeocodingService(request_delay=0)

    def plan_route(self, start_location: str, finish_location: str) -> RouteResult:
        start = self.geocode_location(start_location)
        finish = self.geocode_location(finish_location)
        return self.get_route(start, finish)

    def geocode_location(self, location: str) -> Coordinates:
        location = location.strip()
        if not location:
            raise GeocodingError("Location cannot be empty.")

        if not settings.ORS_API_KEY:
            raise GeocodingError("ORS_API_KEY is not configured.")

        coords = self.geocoder.geocode_location(location)
        if coords is None:
            raise GeocodingError(f"Could not geocode location: {location}")

        return coords

    def get_route(self, start: Coordinates, finish: Coordinates) -> RouteResult:
        if not settings.ORS_API_KEY:
            raise ExternalServiceError("ORS_API_KEY is not configured.")

        response = requests.post(
            self.DIRECTIONS_URL,
            params={"api_key": settings.ORS_API_KEY},
            json={
                "coordinates": [
                    [start.longitude, start.latitude],
                    [finish.longitude, finish.latitude],
                ],
            },
            timeout=30,
        )

        if response.status_code == 404:
            raise RouteNotFoundError("No driving route found between the provided locations.")

        if response.status_code != 200:
            raise ExternalServiceError(
                f"Routing service returned status {response.status_code}: {response.text[:200]}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ExternalServiceError("Routing service returned invalid JSON.") from exc

        features = payload.get("features", [])
        if not features:
            raise RouteNotFoundError("No driving route found between the provided locations.")

        feature = features[0]
        geometry = feature.get("geometry")
        if not geometry or geometry.get("type") != "LineString":
            raise RouteNotFoundError("Routing service did not return a valid route geometry.")

        summary = feature.get("properties", {}).get("summary", {})
        distance_meters = summary.get("distance")
        duration_seconds = summary.get("duration")

        if distance_meters is None or duration_seconds is None:
            raise ExternalServiceError("Routing service response is missing distance or duration.")

        return RouteResult(
            start=start,
            end=finish,
            geometry=geometry,
            distance_miles=distance_meters / METERS_PER_MILE,
            duration_seconds=float(duration_seconds),
        )
