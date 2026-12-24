"""Clip Natural Earth 1:10m archives. Build from local data without network access."""

import argparse
from pathlib import Path

import shapefile
from shapely.geometry import box, shape

area = box(-99, 30, -61, 53)


def paths(geometry):
    if geometry.is_empty:
        return
    if hasattr(geometry, "geoms"):
        for geom in geometry.geoms:
            yield from paths(geom)
    elif geometry.geom_type == "Polygon":
        if geometry.area < 0.002:
            return
        yield from paths(geometry.exterior)
        for inner in geometry.interiors:
            yield from paths(inner)
    elif geometry.geom_type in ("LineString", "LinearRing"):
        if geometry.length < 0.04:
            return
        yield (
            "M"
            + " ".join(f"{(x + 80) * 40:.1f},{(41.4 - y) * 53:.1f}" for x, y, *_ in geometry.coords)
            + ("Z" if geometry.is_ring else "")
        )


LAYERS = [
    ("land", 'fill="#192c42" stroke="#395671" stroke-width="1"', 0.016),
    ("rivers_lake_centerlines", 'stroke="#27435b" stroke-width=".7"', 0.02),
    ("roads", 'stroke="#2c4156" stroke-width=".62"', 0.028),
    ("admin_1_states_provinces_lines", 'stroke="#425771" stroke-width=".9"', 0.014),
    ("admin_0_boundary_lines_land", 'stroke="#48607b" stroke-width="1"', 0.014),
    ("lakes", 'fill="#0b192b" stroke="#385671" stroke-width=".9"', 0.012),
]


def build(source, output):
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-760 -614.8 1520 1219" fill="none" fill-rule="evenodd">',
        "<!-- Natural Earth, 1:10m, cropped and simplified -->",
    ]
    for layer, style, tol in LAYERS:
        archive = source / f"ne_10m_{layer}.zip"
        with shapefile.Reader(str(archive)) as file:
            data = []
            for obj in file.iterShapes(bbox=area.bounds):
                if not obj.shapeType:
                    continue
                geom = shape(obj.__geo_interface__)
                if not geom.is_valid:
                    geom = geom.buffer(0)
                data.extend(paths(geom.intersection(area).simplify(tol)))
            print(layer, len(data))
            svg.append(f'<path {style} d="{"".join(data)}"/>')
    svg.append("</svg>")
    output.write_text("\n".join(svg), encoding="utf8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Directory of ne_10m_*.zip archives")
    parser.add_argument("--output", type=Path, default=Path("static/img/region.svg"))
    args = parser.parse_args()
    build(args.source, args.output)
