from math import asin, cos, radians, sin, sqrt

from app.location.models import Coordinates


def straight_line_km(origin: Coordinates, destination: Coordinates) -> float:
    """Return great-circle distance in kilometers, independent of travel routes."""
    start, end = radians(origin.latitude), radians(destination.latitude)
    delta = radians(destination.longitude - origin.longitude)
    arc = sin((end - start) / 2) ** 2 + cos(start) * cos(end) * sin(delta / 2) ** 2
    return 2 * 6371.0088 * asin(sqrt(min(1, max(0, arc))))
