"""Pure geographic helpers."""
import math

from app.enums import THREAT_WEIGHT


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))   # min() guards rounding above 1


def heatmap_points(rows, cell: float) -> list[list[float]]:
    """rows of (lat, lng, threat_level) -> [lat, lng, weight] per grid cell."""
    if cell <= 0:
        raise ValueError("cell size must be positive")
    totals: dict[tuple[int, int], int] = {}
    for lat, lng, level in rows:
        if lat is None or lng is None:
            continue
        key = (math.floor(lat / cell), math.floor(lng / cell))
        totals[key] = totals.get(key, 0) + THREAT_WEIGHT.get(level, 1)   # unclassified counts as 1
    return [[round((a + 0.5) * cell, 6), round((b + 0.5) * cell, 6), w]
            for (a, b), w in sorted(totals.items())]
