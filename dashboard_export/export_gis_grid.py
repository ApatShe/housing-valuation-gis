"""GIS tab data: a fishnet (grid) choropleth of median price/m2 over central Asker.

A standard GIS spatial-aggregation technique (Qiusheng Wu, ch. on vector analysis / spatial join):
bin point sales into a regular grid in a projected CRS, summarise per cell, render as a choropleth.
Writes apatshe.github.io/data/gis_grid.geojson (grid cells) + gis_points.geojson (the 12-mo sales).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import box

SRC = Path("/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet")
OUT = Path("/home/apatshe/personal/housing/apatshe.github.io/data")
CENTRE_LONLAT = (10.435, 59.833)  # Asker sentrum / Trekanten
CENTRAL_RADIUS_KM = 3.5  # grid extent around sentrum = the central focus area
GRID_CELL_SIZE_M = 400
MIN_SALES_PER_CELL = 3  # cells need at least this many sales to be shown (privacy + signal)
RECENT_SALES_MIN_YEAR = 2018  # a spatial price/m2 map must not pool 1988-2023 nominal prices
OUTLIER_IQR_FENCE_MULT = 1.5
OVERLAY_WINDOW_START = pd.Timestamp("2021-02-02")
OVERLAY_WINDOW_END = pd.Timestamp("2022-02-02")
LEGEND_QUANTILES = [0, 0.2, 0.4, 0.6, 0.8, 1]

DWELLING_TYPE_NORWEGIAN_TO_ENGLISH = {
    "Enebolig": "Detached",
    "Enebolig m/hybel/sokkelleil.": "Detached + unit",
    "Tomannsbolig, vertikaldelt": "Semi-detached",
    "Tomannsbolig, horisontaldelt": "Semi-detached",
    "Rekkehus": "Terraced",
    "Kjede/atriumhus": "Linked",
}
SINGLE_DWELLING_TYPES = list(DWELLING_TYPE_NORWEGIAN_TO_ENGLISH)


def load_clean_sales(src: Path) -> gpd.GeoDataFrame:
    sales = gpd.read_parquet(src)
    sales["price"] = pd.to_numeric(sales["eiendomkjopesum"], errors="coerce")
    sales["bra"] = pd.to_numeric(sales["bruksarealtilbolig"], errors="coerce")
    sales["units"] = pd.to_numeric(sales["antallboenheter"], errors="coerce")
    sales["date"] = pd.to_datetime(sales["eiendomomsetningsdato"], unit="ms", errors="coerce")

    clean = sales[
        (sales.eiendomomsetningstype == "Fritt salg")
        & (sales.units == 1)
        & sales.bygningstype.isin(SINGLE_DWELLING_TYPES)
        & (sales.bra > 0)
        & (sales.price > 1e4)
        & sales.date.notna()
    ].copy()
    clean["ppm2"] = clean.price / clean.bra
    low_cutoff, high_cutoff = clean.ppm2.quantile(0.01), clean.ppm2.quantile(0.99)
    clean = clean[clean.ppm2.between(low_cutoff, high_cutoff)].copy()
    clean["type_en"] = clean.bygningstype.map(DWELLING_TYPE_NORWEGIAN_TO_ENGLISH)
    return clean


def add_distance_from_centre(clean_sales: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    projected = clean_sales.to_crs(25833)
    centre = gpd.GeoSeries.from_xy([CENTRE_LONLAT[0]], [CENTRE_LONLAT[1]], crs=4326).to_crs(25833).iloc[0]
    clean_sales = clean_sales.copy()
    clean_sales["x"], clean_sales["y"] = projected.geometry.x.values, projected.geometry.y.values
    clean_sales["dist_km"] = np.hypot(clean_sales.x - centre.x, clean_sales.y - centre.y) / 1000
    return clean_sales


def select_grid_points(clean_sales: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    recent = clean_sales[clean_sales.date.dt.year >= RECENT_SALES_MIN_YEAR]
    central = recent[recent.dist_km <= CENTRAL_RADIUS_KM]
    lower_quartile, upper_quartile = central.ppm2.quantile(0.25), central.ppm2.quantile(0.75)
    fence = OUTLIER_IQR_FENCE_MULT * (upper_quartile - lower_quartile)
    return recent[
        (recent.dist_km <= CENTRAL_RADIUS_KM) & recent.ppm2.between(lower_quartile - fence, upper_quartile + fence)
    ].copy()


def build_grid_cells(grid_points: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Snap each point to a fishnet cell, summarise, build cell polygons (EPSG:25833 -> 4326)."""
    grid_points = grid_points.copy()
    grid_points["cell_x"] = np.floor(grid_points.x / GRID_CELL_SIZE_M).astype(int)
    grid_points["cell_y"] = np.floor(grid_points.y / GRID_CELL_SIZE_M).astype(int)

    cell_stats = (
        grid_points.groupby(["cell_x", "cell_y"])
        .agg(ppm2=("ppm2", "median"), n=("ppm2", "size"))
        .reset_index()
    )
    cell_stats = cell_stats[cell_stats.n >= MIN_SALES_PER_CELL]

    cell_geometries = [
        box(cell_x * GRID_CELL_SIZE_M, cell_y * GRID_CELL_SIZE_M,
            (cell_x + 1) * GRID_CELL_SIZE_M, (cell_y + 1) * GRID_CELL_SIZE_M)
        for cell_x, cell_y in zip(cell_stats.cell_x, cell_stats.cell_y)
    ]
    cells = gpd.GeoDataFrame(cell_stats, geometry=cell_geometries, crs=25833).to_crs(4326)
    cells["ppm2"] = cells.ppm2.round().astype(int)
    cells["n"] = cells.n.astype(int)
    return cells[["ppm2", "n", "geometry"]]


def build_overlay_points(grid_points: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """The 12-month window sales, as points, for an overlay on the choropleth."""
    window = grid_points[
        (grid_points.dist_km <= CENTRAL_RADIUS_KM)
        & (grid_points.date > OVERLAY_WINDOW_START)
        & (grid_points.date <= OVERLAY_WINDOW_END)
    ].copy()
    return gpd.GeoDataFrame(
        {"ppm2": window.ppm2.round().astype(int), "type": window.type_en, "price": window.price.astype(int)},
        geometry=window.geometry.values,
        crs=4326,
    )


def main() -> None:
    clean_sales = load_clean_sales(SRC)
    clean_sales = add_distance_from_centre(clean_sales)
    grid_points = select_grid_points(clean_sales)

    cells = build_grid_cells(grid_points)
    cells.to_file(OUT / "gis_grid.geojson", driver="GeoJSON")

    overlay_points = build_overlay_points(grid_points)
    overlay_points.to_file(OUT / "gis_points.geojson", driver="GeoJSON")

    legend_breaks = [int(round(q)) for q in cells.ppm2.quantile(LEGEND_QUANTILES).tolist()]
    (OUT / "gis_meta.json").write_text(json.dumps({
        "centre": list(CENTRE_LONLAT),
        "cell_m": GRID_CELL_SIZE_M,
        "min_n": MIN_SALES_PER_CELL,
        "n_cells": len(cells),
        "n_points": len(overlay_points),
        "ppm2_breaks": legend_breaks,
        "note": ("Median price/m2 per 400 m grid cell, single-dwelling open-market sales, cells with "
                 "fewer than 3 sales hidden. Spatial aggregation after Qiusheng Wu, Intro to GIS Programming."),
        "source": "Geodata 'Matrikkelbygg_Salg' (public ArcGIS).",
    }, ensure_ascii=False, indent=2))

    print(f"grid cells: {len(cells)} (>= {MIN_SALES_PER_CELL} sales) | "
          f"12-mo points: {len(overlay_points)} | ppm2 breaks: {legend_breaks}")
    print("cell ppm2 range:", int(cells.ppm2.min()), "-", int(cells.ppm2.max()))


if __name__ == "__main__":
    main()
