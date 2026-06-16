class RoutingError(Exception):
    """Base error for routing and geocoding failures."""


class GeocodingError(RoutingError):
    """Raised when a location cannot be geocoded."""


class RouteNotFoundError(RoutingError):
    """Raised when no driving route exists between two points."""


class ExternalServiceError(RoutingError):
    """Raised when an upstream routing API fails."""
