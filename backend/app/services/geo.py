"""Resolve known NYC places and group incident points into approximate zones."""
from math import floor

from app.enums import Borough

# Reference points are approximate neighborhood or borough centers.
PLACES = {
    "manhattan": (Borough.MANHATTAN, 40.7831, -73.9712),
    "midtown": (Borough.MANHATTAN, 40.7549, -73.9840),
    "times square": (Borough.MANHATTAN, 40.7580, -73.9855),
    "central park": (Borough.MANHATTAN, 40.7829, -73.9654),
    "brooklyn": (Borough.BROOKLYN, 40.6782, -73.9442),
    "downtown brooklyn": (Borough.BROOKLYN, 40.6928, -73.9903),
    "queens": (Borough.QUEENS, 40.7282, -73.7949),
    "long island city": (Borough.QUEENS, 40.7447, -73.9485),
    "bronx": (Borough.BRONX, 40.8448, -73.8648),
    "the bronx": (Borough.BRONX, 40.8448, -73.8648),
    "staten island": (Borough.STATEN_ISLAND, 40.5795, -74.1502),
    # Fictional archive locations are assigned to demonstration zones.
    "baxter building": (Borough.MANHATTAN, 40.7516, -73.9787),
    "baxter research annex": (Borough.MANHATTAN, 40.7516, -73.9787),
    "union transit hall": (Borough.MANHATTAN, 40.7359, -73.9911),
    "pier 42 terminal": (Borough.MANHATTAN, 40.7113, -73.9786),
    "west canal depot": (Borough.BROOKLYN, 40.6742, -73.9951),
    "central survey lab": (Borough.QUEENS, 40.7464, -73.9475),
    "north market hall": (Borough.BRONX, 40.8359, -73.8991),
    "harbor relay hub": (Borough.STATEN_ISLAND, 40.6437, -74.0767),
    "east storage yard": (Borough.QUEENS, 40.7290, -73.8386),
}

CELL_SIZE = 0.025
WEIGHT = {"unclassified": 0, "low": 1, "moderate": 2, "high": 3}
LEVEL_BANDS = {"Low": "low", "Medium": "moderate", "High": "high", "Critical": "high"}


def incident_borough(incident):
    known = PLACES.get((incident.location or "").strip().lower())
    return incident.borough or (known[0] if known else None)


def map_position(incident):
    if incident.latitude is not None and incident.longitude is not None:
        return incident.latitude, incident.longitude, "recorded"
    known = PLACES.get((incident.location or "").strip().lower())
    borough = incident_borough(incident)
    if known and borough == known[0]:
        return known[1], known[2], "approximate"
    if borough:
        place = PLACES[borough.lower()]
        return place[1], place[2], "approximate"
    return None


def heat_map(incidents):
    points, cells = [], {}
    unmapped = 0
    for row in incidents:
        position = map_position(row)
        if position is None:
            unmapped += 1
            continue
        lat, lng, precision = position
        band = LEVEL_BANDS.get(row.threat_level, "unclassified")
        points.append({
            "incident_id": row.id, "location": row.location, "latitude": lat, "longitude": lng,
            "precision": precision, "band": band, "needs_reassessment": row.needs_reassessment,
        })
        cell = floor(lat / CELL_SIZE), floor(lng / CELL_SIZE)
        if cell not in cells:
            bottom, left = cell[0] * CELL_SIZE, cell[1] * CELL_SIZE
            cells[cell] = {
                "id": f"{cell[0]}:{cell[1]}", "south": bottom, "west": left,
                "north": bottom + CELL_SIZE, "east": left + CELL_SIZE,
                "band": "unclassified", "count": 0, "reassessment_count": 0,
            }
        zone = cells[cell]
        zone["count"] += 1
        zone["reassessment_count"] += row.needs_reassessment
        if WEIGHT[band] > WEIGHT[zone["band"]]:
            zone["band"] = band
    return {"zones": list(cells.values()), "points": points, "unmapped_count": unmapped}
