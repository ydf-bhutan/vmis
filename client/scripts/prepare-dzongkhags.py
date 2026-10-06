"""Prepare the Bhutan NSDI Dzongkhag GeoJSON for the landing-page SVG map.

Download the source from the URL documented in features/dzongkhags/data/README.md,
then run: python scripts/prepare-dzongkhags.py path/to/source.geojson
"""

import json
import sys
from pathlib import Path


TOLERANCE_SQUARED = 0.0012**2
OUTPUT = Path(__file__).resolve().parents[1] / "public/maps/bhutan-dzongkhags.geojson"


def distance_squared(point, start, end):
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if dx == dy == 0:
        return (point[0] - start[0]) ** 2 + (point[1] - start[1]) ** 2
    position = max(
        0.0,
        min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy)),
    )
    return (point[0] - start[0] - position * dx) ** 2 + (
        point[1] - start[1] - position * dy
    ) ** 2


def simplify_line(points):
    if len(points) <= 2:
        return points
    keep = {0, len(points) - 1}
    segments = [(0, len(points) - 1)]
    while segments:
        first, last = segments.pop()
        distances = (
            (distance_squared(points[index], points[first], points[last]), index)
            for index in range(first + 1, last)
        )
        maximum, index = max(distances, default=(0, first))
        if maximum > TOLERANCE_SQUARED:
            keep.add(index)
            segments.extend(((first, index), (index, last)))
    return [points[index] for index in sorted(keep)]


def simplify_ring(coordinates):
    points = []
    for coordinate in coordinates[:-1]:
        rounded = [round(coordinate[0], 5), round(coordinate[1], 5)]
        if not points or points[-1] != rounded:
            points.append(rounded)

    if len(points) < 3:
        raise ValueError("Source contains an invalid polygon ring")

    start = points[0]
    pivot = max(
        range(1, len(points)),
        key=lambda index: (points[index][0] - start[0]) ** 2
        + (points[index][1] - start[1]) ** 2,
    )
    simplified = simplify_line(points[: pivot + 1])[:-1] + simplify_line(
        points[pivot:] + [start]
    )
    return simplified if len(simplified) >= 4 else points + [start]


def main(source_path):
    source = json.loads(Path(source_path).read_text(encoding="utf-8-sig"))
    features = []
    for feature in source["features"]:
        geometry = feature["geometry"]
        if geometry["type"] != "Polygon":
            raise ValueError(f"Unexpected geometry: {geometry['type']}")
        properties = feature["properties"]
        code = properties["dzo_code"]
        name = properties["dzongkhag"]
        if not isinstance(code, str) or not isinstance(name, str):
            raise ValueError("Every dzongkhag must have a code and name")
        features.append(
            {
                "type": "Feature",
                "properties": {"code": code, "name": name},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [simplify_ring(ring) for ring in geometry["coordinates"]],
                },
            }
        )

    if len(features) != 20 or len({item["properties"]["code"] for item in features}) != 20:
        raise ValueError("Expected 20 distinct dzongkhags")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"Wrote {len(features)} dzongkhags to {OUTPUT} ({OUTPUT.stat().st_size} bytes)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/prepare-dzongkhags.py path/to/source.geojson")
    main(sys.argv[1])
