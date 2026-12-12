"""Bounding-box validation and named presets (Indonesia AOIs)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class BBox:
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

    def to_csw(self) -> str:
        return f"{self.min_lon},{self.min_lat},{self.max_lon},{self.max_lat}"

    def as_tuple(self) -> tuple[float, float, float, float]:
        return (self.min_lon, self.min_lat, self.max_lon, self.max_lat)


# Approximate research presets (WGS84). Validated ranges only.
PRESETS: Mapping[str, BBox] = {
    # Sunda Strait between Java and Sumatra
    "sunda-strait": BBox(105.0, -7.0, 106.5, -5.5),
    "sunda": BBox(105.0, -7.0, 106.5, -5.5),
    # Banten province / west Java coastal AOI
    "banten": BBox(105.0, -7.5, 106.8, -5.8),
    # Indonesia roughly (western–eastern extent, south–north)
    "indonesia": BBox(95.0, -11.0, 141.0, 6.0),
}


class BBoxError(ValueError):
    """Invalid bounding box."""


def validate_bbox(
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
) -> BBox:
    """Validate lon∈[-180,180], lat∈[-90,90], and min≤max (sample script rules)."""
    for name, val in (
        ("min_lon", min_lon),
        ("min_lat", min_lat),
        ("max_lon", max_lon),
        ("max_lat", max_lat),
    ):
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            raise BBoxError(f"{name} must be numeric, got {val!r}")

    if not (-180.0 <= min_lon <= 180.0):
        raise BBoxError(f"min_lon out of range [-180,180]: {min_lon}")
    if not (-180.0 <= max_lon <= 180.0):
        raise BBoxError(f"max_lon out of range [-180,180]: {max_lon}")
    if not (-90.0 <= min_lat <= 90.0):
        raise BBoxError(f"min_lat out of range [-90,90]: {min_lat}")
    if not (-90.0 <= max_lat <= 90.0):
        raise BBoxError(f"max_lat out of range [-90,90]: {max_lat}")
    if min_lon > max_lon:
        raise BBoxError(f"min_lon ({min_lon}) > max_lon ({max_lon})")
    if min_lat > max_lat:
        raise BBoxError(f"min_lat ({min_lat}) > max_lat ({max_lat})")
    return BBox(float(min_lon), float(min_lat), float(max_lon), float(max_lat))


def parse_bbox(text: str) -> BBox:
    """Parse 'min_lon,min_lat,max_lon,max_lat'."""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 4:
        raise BBoxError(
            "BBOX must contain exactly four values: min_lon,min_lat,max_lon,max_lat"
        )
    try:
        nums = [float(p) for p in parts]
    except ValueError as exc:
        raise BBoxError(f"BBOX values must be numeric: {text!r}") from exc
    return validate_bbox(*nums)


def resolve_bbox(preset: str | None = None, bbox: str | None = None) -> BBox | None:
    """Resolve preset name and/or explicit bbox string. Explicit wins if both set."""
    if bbox:
        return parse_bbox(bbox)
    if preset:
        key = preset.strip().lower().replace("_", "-").replace(" ", "-")
        if key not in PRESETS:
            known = ", ".join(sorted(PRESETS))
            raise BBoxError(f"Unknown preset {preset!r}. Known: {known}")
        return PRESETS[key]
    return None
