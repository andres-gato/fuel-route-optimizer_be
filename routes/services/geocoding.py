import json
import time
from dataclasses import dataclass
from pathlib import Path

import requests
from django.conf import settings


@dataclass(frozen=True)
class Coordinates:
    latitude: float
    longitude: float


class GeocodingService:
    PHOTON_URL = "https://photon.komoot.io/api/"
    ORS_GEOCODE_URL = "https://api.openrouteservice.org/geocode/search"
    USER_AGENT = "spotter-fuel-route/1.0"

    def __init__(self, cache_path: Path | None = None, request_delay: float = 0.05):
        self.cache_path = cache_path or (settings.BASE_DIR / "data" / "geocode_cache.json")
        self.request_delay = request_delay
        self._cache = self._load_cache()

    def _load_cache(self) -> dict:
        if not self.cache_path.exists():
            return {"city": {}, "address": {}, "location": {}}
        with self.cache_path.open(encoding="utf-8") as handle:
            data = json.load(handle)
        return {
            "city": data.get("city", {}),
            "address": data.get("address", {}),
            "location": data.get("location", {}),
        }

    def geocode_location(self, location: str) -> Coordinates | None:
        """Geocode a user-facing location such as 'Los Angeles, CA'."""
        cache_key = location.strip().lower()
        cached = self._cache["location"].get(cache_key)
        if cached:
            return Coordinates(cached["lat"], cached["lng"])

        if not settings.ORS_API_KEY:
            return None

        query = location if "usa" in location.lower() else f"{location}, USA"
        coords = self._geocode_with_ors(query)
        if coords:
            self._cache["location"][cache_key] = {
                "lat": coords.latitude,
                "lng": coords.longitude,
            }
            self._sleep()
        return coords

    def save_cache(self):
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        with self.cache_path.open("w", encoding="utf-8") as handle:
            json.dump(self._cache, handle, indent=2)

    def geocode_station(self, address: str, city: str, state: str) -> tuple[Coordinates | None, str]:
        address_key = f"{address}|{city}|{state}".lower()
        cached = self._cache["address"].get(address_key)
        if cached:
            return Coordinates(cached["lat"], cached["lng"]), "address"

        if settings.ORS_API_KEY:
            coords = self._geocode_with_ors(f"{address}, {city}, {state}, USA")
            if coords:
                self._cache["address"][address_key] = {
                    "lat": coords.latitude,
                    "lng": coords.longitude,
                }
                self._sleep()
                return coords, "address"

        city_coords = self.geocode_city(city, state)
        if city_coords:
            return city_coords, "city"

        return None, "failed"

    def geocode_city(self, city: str, state: str) -> Coordinates | None:
        cache_key = f"{city}|{state}".lower()
        cached = self._cache["city"].get(cache_key)
        if cached:
            return Coordinates(cached["lat"], cached["lng"])

        coords = self._geocode_with_photon(f"{city}, {state}, USA")
        if coords:
            self._cache["city"][cache_key] = {
                "lat": coords.latitude,
                "lng": coords.longitude,
            }
            self._sleep()
        return coords

    def _geocode_with_ors(self, query: str) -> Coordinates | None:
        response = requests.get(
            self.ORS_GEOCODE_URL,
            params={
                "api_key": settings.ORS_API_KEY,
                "text": query,
                "boundary.country": "USA",
                "size": 1,
            },
            timeout=15,
        )
        if response.status_code != 200:
            return None

        features = response.json().get("features", [])
        if not features:
            return None

        longitude, latitude = features[0]["geometry"]["coordinates"]
        return Coordinates(latitude=latitude, longitude=longitude)

    def _geocode_with_photon(self, query: str) -> Coordinates | None:
        response = requests.get(
            self.PHOTON_URL,
            params={"q": query, "limit": 1},
            headers={"User-Agent": self.USER_AGENT},
            timeout=15,
        )
        if response.status_code != 200:
            return None

        try:
            features = response.json().get("features", [])
        except ValueError:
            return None

        if not features:
            return None

        longitude, latitude = features[0]["geometry"]["coordinates"]
        return Coordinates(latitude=latitude, longitude=longitude)

    def _sleep(self):
        if self.request_delay:
            time.sleep(self.request_delay)
