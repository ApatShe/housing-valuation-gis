"""Generate aligned basemaps + Manim FRAME coordinates for the Asker map scenes.

So the scene never has to reproject: it just places the PNG at the given width/height
(centred at ORIGIN) at low opacity, and drops dots/buildings at the given (x,y) frame
coords. Two layouts:
  wide  - all cleaned sales over an Asker-wide basemap (roads + place names)
  zoom  - the comparables neighbourhood over a street-level basemap (street names)

Writes to ~/personal/manim/scenes/data/: asker_basemap_wide.png, asker_basemap_zoom.png,
avm_layout.json.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import contextily as cx
from pyproj import Transformer

OUT_DIR = Path("/home/apatshe/personal/manim/scenes/data")
WGS84_TO_WEBMERCATOR = Transformer.from_crs(4326, 3857, always_xy=True)
BASEMAP_PROVIDER = cx.providers.CartoDB.Voyager  # roads + place/street labels
FRAME_WIDTH, FRAME_HEIGHT = 10.0, 5.6  # frame box the map fits into (centred at ORIGIN)
ZOOM_ASPECT_RATIO = FRAME_WIDTH / FRAME_HEIGHT

WIDE_ZOOM_LEVEL = 12
WIDE_MARGIN_FRACTION = 0.04
TIGHT_ZOOM_MARGIN_FRACTION = 0.15  # Part 4 comparables, unchanged framing
TIGHT_ZOOM_LEVEL = 17
WIDE_CONTEXT_MARGIN_FRACTION = 1.10  # Part 5 map beat: streets/footprints stay visible
WIDE_CONTEXT_ZOOM_LEVEL = 18


def to_web_mercator(lon: float, lat: float) -> tuple:
    return WGS84_TO_WEBMERCATOR.transform(lon, lat)


def fetch_basemap_image(west: float, south: float, east: float, north: float, zoom: int):
    """Returns (image, extent) with extent = (west, east, south, north)."""
    return cx.bounds2img(west, south, east, north, zoom=zoom, source=BASEMAP_PROVIDER, ll=False)


def compute_frame_layout(extent: tuple):
    """Maps web-mercator (x, y) to Manim frame coords centred at ORIGIN, scaled
    to fit within (FRAME_WIDTH, FRAME_HEIGHT). Returns (to_frame_coords, frame_width, frame_height)."""
    west, east, south, north = extent
    center_x, center_y = (west + east) / 2, (south + north) / 2
    bounds_width, bounds_height = east - west, north - south
    scale = min(FRAME_WIDTH / bounds_width, FRAME_HEIGHT / bounds_height)

    def to_frame_coords(x, y):
        return [round((x - center_x) * scale, 4), round((y - center_y) * scale, 4)]

    return to_frame_coords, round(bounds_width * scale, 4), round(bounds_height * scale, 4)


def build_wide_layout(points: list) -> dict:
    """All cleaned sales over an Asker-wide basemap."""
    x_coords, y_coords = zip(*[to_web_mercator(point[0], point[1]) for point in points])
    margin_x = WIDE_MARGIN_FRACTION * (max(x_coords) - min(x_coords))
    margin_y = WIDE_MARGIN_FRACTION * (max(y_coords) - min(y_coords))

    image, extent = fetch_basemap_image(
        min(x_coords) - margin_x, min(y_coords) - margin_y,
        max(x_coords) + margin_x, max(y_coords) + margin_y,
        zoom=WIDE_ZOOM_LEVEL,
    )
    plt.imsave(OUT_DIR / "asker_basemap_wide.png", image)

    to_frame_coords, frame_width, frame_height = compute_frame_layout(extent)
    return {
        "image": "asker_basemap_wide.png",
        "width": frame_width,
        "height": frame_height,
        "points": [to_frame_coords(*to_web_mercator(point[0], point[1])) + [point[2]] for point in points],
    }


def build_zoom_layout(cluster: dict, margin_fraction: float, out_png_name: str, zoom_level: int) -> tuple:
    """Fetch a cropped 16:9 street basemap around the cluster and return
    (layout_block, (frame_width, frame_height)). `margin_fraction` is the
    fractional padding around the outermost dot; a larger margin zooms OUT
    (more surrounding context)."""
    cluster_points = [cluster["target"]] + cluster["comps"] + [cluster["outlier"]]
    cluster_x, cluster_y = zip(*[to_web_mercator(point[0], point[1]) for point in cluster_points])
    center_x, center_y = (min(cluster_x) + max(cluster_x)) / 2, (min(cluster_y) + max(cluster_y)) / 2
    half_width = max((max(cluster_x) - min(cluster_x)) / 2, 1.0) * (1 + margin_fraction)
    half_height = max((max(cluster_y) - min(cluster_y)) / 2, 1.0) * (1 + margin_fraction)
    # Expand the binding axis so half_width / half_height == ZOOM_ASPECT_RATIO (no stretch).
    if half_width / half_height < ZOOM_ASPECT_RATIO:
        half_width = half_height * ZOOM_ASPECT_RATIO
    else:
        half_height = half_width / ZOOM_ASPECT_RATIO
    request_west, request_east = center_x - half_width, center_x + half_width
    request_south, request_north = center_y - half_height, center_y + half_height

    # bounds2img snaps out to whole tiles -> larger (non-16:9) extent; crop the
    # fetched image + extent back to exactly the requested 16:9 box so the dots
    # fill the frame and the basemap keeps the frame's aspect ratio.
    image, extent = fetch_basemap_image(request_west, request_south, request_east, request_north, zoom=zoom_level)
    fetched_west, fetched_east, fetched_south, fetched_north = extent
    n_rows, n_cols = image.shape[:2]
    col_start = max(0, int(round((request_west - fetched_west) / (fetched_east - fetched_west) * n_cols)))
    col_end = min(n_cols, int(round((request_east - fetched_west) / (fetched_east - fetched_west) * n_cols)))
    row_start = max(0, int(round((fetched_north - request_north) / (fetched_north - fetched_south) * n_rows)))  # top = N
    row_end = min(n_rows, int(round((fetched_north - request_south) / (fetched_north - fetched_south) * n_rows)))  # bottom = S
    image = image[row_start:row_end, col_start:col_end]
    extent = (request_west, request_east, request_south, request_north)

    plt.imsave(OUT_DIR / out_png_name, image)
    to_frame_coords, frame_width, frame_height = compute_frame_layout(extent)
    layout_block = {
        "image": out_png_name,
        "width": frame_width,
        "height": frame_height,
        "target": to_frame_coords(*to_web_mercator(*cluster["target"][:2])) + [cluster["target"][2]],
        "comps": [to_frame_coords(*to_web_mercator(comp[0], comp[1])) + [comp[2]] for comp in cluster["comps"]],
        "outlier": to_frame_coords(*to_web_mercator(*cluster["outlier"][:2])) + [cluster["outlier"][2]],
        "neighbourhood_median": cluster["neighbourhood_median"],
        "outlier_pct_above": cluster["outlier_pct_above"],
    }
    return layout_block, (frame_width, frame_height)


def main() -> None:
    points = json.loads((OUT_DIR / "avm_points.json").read_text())["points"]
    cluster = json.loads((OUT_DIR / "avm_cluster.json").read_text())

    wide_layout = build_wide_layout(points)
    tight_zoom, (tight_width, tight_height) = build_zoom_layout(
        cluster, TIGHT_ZOOM_MARGIN_FRACTION, "asker_basemap_zoom.png", TIGHT_ZOOM_LEVEL
    )
    wide_zoom, (wide_zoom_width, wide_zoom_height) = build_zoom_layout(
        cluster, WIDE_CONTEXT_MARGIN_FRACTION, "asker_basemap_zoom_wide.png", WIDE_CONTEXT_ZOOM_LEVEL
    )

    (OUT_DIR / "avm_layout.json").write_text(json.dumps(
        {"wide": wide_layout, "zoom": tight_zoom, "zoom_wide": wide_zoom}, ensure_ascii=False
    ))

    print("wide:", wide_layout["width"], "x", wide_layout["height"], "| points", len(wide_layout["points"]),
          "| x-range", round(min(p[0] for p in wide_layout["points"]), 2),
          round(max(p[0] for p in wide_layout["points"]), 2))
    print("zoom:", tight_width, "x", tight_height, "| target", tight_zoom["target"], "| outlier", tight_zoom["outlier"])
    print("zoom_wide:", wide_zoom_width, "x", wide_zoom_height, "| target", wide_zoom["target"],
          "| outlier", wide_zoom["outlier"],
          "| comps x-range",
          round(min(c[0] for c in wide_zoom["comps"]), 2),
          round(max(c[0] for c in wide_zoom["comps"]), 2))
    print("PNGs:", [p.name for p in OUT_DIR.glob("asker_basemap_*.png")])


if __name__ == "__main__":
    main()
