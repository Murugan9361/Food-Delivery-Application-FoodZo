import math


def haversine(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in meters."""
    R = 6371000  # Earth radius in meters
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlambda = math.radians(float(lon2) - float(lon1))
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def validate_coordinates(lat, lng):
    """Return (lat, lng) as floats or raise ValueError."""
    try:
        lat = float(lat)
        lng = float(lng)
    except (TypeError, ValueError):
        raise ValueError("lat and lng must be numbers.")
    if not (-90 <= lat <= 90):
        raise ValueError("lat must be between -90 and 90.")
    if not (-180 <= lng <= 180):
        raise ValueError("lng must be between -180 and 180.")
    return lat, lng
