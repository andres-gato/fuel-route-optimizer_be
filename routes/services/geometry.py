import math

EARTH_RADIUS_MILES = 3958.8


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def interpolate_point(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
    fraction: float,
) -> tuple[float, float]:
    fraction = max(0.0, min(1.0, fraction))
    return (
        lat1 + (lat2 - lat1) * fraction,
        lng1 + (lng2 - lng1) * fraction,
    )


def iter_route_points(coordinates: list[list[float]]):
    """Yield (latitude, longitude, cumulative_miles) for each route vertex."""
    if not coordinates:
        return

    cumulative_miles = 0.0
    lng, lat = coordinates[0]
    yield lat, lng, cumulative_miles

    for index in range(1, len(coordinates)):
        prev_lng, prev_lat = coordinates[index - 1]
        lng, lat = coordinates[index]
        segment_miles = haversine_miles(prev_lat, prev_lng, lat, lng)
        cumulative_miles += segment_miles
        yield lat, lng, cumulative_miles


def polyline_length_miles(coordinates: list[list[float]]) -> float:
    total = 0.0
    for index in range(1, len(coordinates)):
        prev_lng, prev_lat = coordinates[index - 1]
        lng, lat = coordinates[index]
        total += haversine_miles(prev_lat, prev_lng, lat, lng)
    return total


def point_at_distance(coordinates: list[list[float]], target_miles: float) -> tuple[float, float]:
    if not coordinates:
        raise ValueError("Route coordinates cannot be empty.")

    if target_miles <= 0:
        lng, lat = coordinates[0]
        return lat, lng

    traveled = 0.0
    for index in range(1, len(coordinates)):
        prev_lng, prev_lat = coordinates[index - 1]
        lng, lat = coordinates[index]
        segment_miles = haversine_miles(prev_lat, prev_lng, lat, lng)

        if traveled + segment_miles >= target_miles:
            remaining = target_miles - traveled
            fraction = remaining / segment_miles if segment_miles else 0.0
            return interpolate_point(prev_lat, prev_lng, lat, lng, fraction)

        traveled += segment_miles

    lng, lat = coordinates[-1]
    return lat, lng
