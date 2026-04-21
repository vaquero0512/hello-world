"""
Geospatial utilities for FMV processing.

Computes sensor footprints on the ground from MISB ST 0601 metadata,
following the same priority logic used by the QGIS FMV plugin:

  Priority 1 — full corner coordinates embedded in KLV (tags 82–89)
  Priority 2 — offset corners relative to frame centre (tags 26–33)
  Priority 3 — FOV + sensor pointing angles (computed from scratch)
"""

import math

_R = 6_378_137.0  # WGS84 semi-major axis (m)


# ---------------------------------------------------------------------------
# Spherical geodesy helpers
# ---------------------------------------------------------------------------

def _destination(lat_deg: float, lon_deg: float, bearing_deg: float, dist_m: float) -> tuple[float, float]:
    """
    Compute destination given start point, bearing, and distance (Haversine / spherical Earth).
    Returns (latitude_deg, longitude_deg).
    """
    d = dist_m / _R
    brng = math.radians(bearing_deg)
    lat1 = math.radians(lat_deg)
    lon1 = math.radians(lon_deg)

    lat2 = math.asin(
        math.sin(lat1) * math.cos(d)
        + math.cos(lat1) * math.sin(d) * math.cos(brng)
    )
    lon2 = lon1 + math.atan2(
        math.sin(brng) * math.sin(d) * math.cos(lat1),
        math.cos(d) - math.sin(lat1) * math.sin(lat2),
    )
    return math.degrees(lat2), math.degrees(lon2)


# ---------------------------------------------------------------------------
# Footprint strategies
# ---------------------------------------------------------------------------

def _footprint_from_full_corners(meta: dict) -> list[list[float]] | None:
    """Strategy 1: use full-precision corner tags 82–89."""
    keys = [("corner_lat1", "corner_lon1"), ("corner_lat2", "corner_lon2"),
            ("corner_lat3", "corner_lon3"), ("corner_lat4", "corner_lon4")]
    if not all(lat in meta and lon in meta for lat, lon in keys):
        return None
    return [[meta[lon], meta[lat]] for lat, lon in keys]


def _footprint_from_offset_corners(meta: dict) -> list[list[float]] | None:
    """Strategy 2: frame-centre lat/lon + offset corner tags 26–33."""
    fc_lat = meta.get("frame_center_lat")
    fc_lon = meta.get("frame_center_lon")
    if fc_lat is None or fc_lon is None:
        return None

    offsets = [
        (meta.get("offset_corner_lat1"), meta.get("offset_corner_lon1")),
        (meta.get("offset_corner_lat2"), meta.get("offset_corner_lon2")),
        (meta.get("offset_corner_lat3"), meta.get("offset_corner_lon3")),
        (meta.get("offset_corner_lat4"), meta.get("offset_corner_lon4")),
    ]
    if any(dlat is None or dlon is None for dlat, dlon in offsets):
        return None

    return [[fc_lon + dlon, fc_lat + dlat] for dlat, dlon in offsets]


def _footprint_from_fov(meta: dict) -> list[list[float]] | None:
    """
    Strategy 3: compute footprint from sensor position, attitude, and FOV.

    The sensor centre ray is defined by:
      abs_azimuth = platform_heading + sensor_rel_azimuth
      elevation   = sensor_rel_elevation   (negative = looking downward)

    For each of the four FOV corners the horizontal azimuth and elevation
    are offset by ±half_hfov / ±half_vfov.  Ground distance is derived from
    the sensor height AGL via:
      ground_dist = height_agl / tan(-corner_elevation)

    MISB corner ordering (image coordinates):
      corner 1 = top-left,  corner 2 = bottom-left,
      corner 3 = bottom-right, corner 4 = top-right
    """
    required = (
        "sensor_lat", "sensor_lon", "sensor_alt",
        "platform_heading", "sensor_rel_azimuth", "sensor_rel_elevation",
        "sensor_hfov", "sensor_vfov",
    )
    if any(meta.get(k) is None for k in required):
        return None

    s_lat  = meta["sensor_lat"]
    s_lon  = meta["sensor_lon"]
    s_alt  = meta["sensor_alt"]
    heading   = meta["platform_heading"]
    rel_az    = meta["sensor_rel_azimuth"]
    rel_el    = meta["sensor_rel_elevation"]
    hfov      = meta["sensor_hfov"]
    vfov      = meta["sensor_vfov"]
    gnd_elev  = meta.get("frame_center_elev", 0.0) or 0.0

    abs_az   = (heading + rel_az) % 360
    height   = s_alt - gnd_elev

    if height <= 0:
        return None

    half_h = hfov / 2.0
    half_v = vfov / 2.0

    # (daz, del_) per MISB corner order: TL, BL, BR, TR
    corner_offsets = [
        (-half_h,  half_v),
        (-half_h, -half_v),
        ( half_h, -half_v),
        ( half_h,  half_v),
    ]

    corners = []
    for daz, del_ in corner_offsets:
        c_az = (abs_az + daz) % 360
        c_el = rel_el + del_

        if c_el >= 0:
            # Ray points at or above horizon — no ground intersection
            return None

        ground_dist = height / math.tan(math.radians(-c_el))
        lat, lon = _destination(s_lat, s_lon, c_az, ground_dist)
        corners.append([lon, lat])

    return corners


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def metadata_to_footprint(meta: dict) -> list[list[float]] | None:
    """
    Derive the four ground-footprint corner points from a MISB ST 0601 metadata dict.

    Returns a list of four [lon, lat] pairs (GeoJSON coordinate order),
    or None if insufficient data is available.
    """
    return (
        _footprint_from_full_corners(meta)
        or _footprint_from_offset_corners(meta)
        or _footprint_from_fov(meta)
    )


def bbox(coords: list[list[float]]) -> tuple[float, float, float, float]:
    """Return (min_lon, min_lat, max_lon, max_lat) bounding box of a coordinate list."""
    lons = [c[0] for c in coords]
    lats = [c[1] for c in coords]
    return min(lons), min(lats), max(lons), max(lats)
