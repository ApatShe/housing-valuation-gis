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
CENTRE_LONLAT = (10.435, 59.833)   # Asker sentrum / Trekanten
SPAN_KM = 3.5       # grid extent (radius) around sentrum = the central focus area
CELL_M = 400        # fishnet cell size
MIN_N = 3           # cells need >= this many sales to be shown (privacy + signal)
TYPE_EN = {"Enebolig": "Detached", "Enebolig m/hybel/sokkelleil.": "Detached + unit",
           "Tomannsbolig, vertikaldelt": "Semi-detached", "Tomannsbolig, horisontaldelt": "Semi-detached",
           "Rekkehus": "Terraced", "Kjede/atriumhus": "Linked"}
DWELL = list(TYPE_EN)

g = gpd.read_parquet(SRC)
g["price"] = pd.to_numeric(g["eiendomkjopesum"], errors="coerce")
g["bra"] = pd.to_numeric(g["bruksarealtilbolig"], errors="coerce")
g["units"] = pd.to_numeric(g["antallboenheter"], errors="coerce")
g["date"] = pd.to_datetime(g["eiendomomsetningsdato"], unit="ms", errors="coerce")
cl = g[(g.eiendomomsetningstype == "Fritt salg") & (g.units == 1) & g.bygningstype.isin(DWELL)
       & (g.bra > 0) & (g.price > 1e4) & g.date.notna()].copy()
cl["ppm2"] = cl.price / cl.bra
lo, hi = cl.ppm2.quantile(0.01), cl.ppm2.quantile(0.99)
cl = cl[cl.ppm2.between(lo, hi)].copy()
cl["type_en"] = cl.bygningstype.map(TYPE_EN)

clm = cl.to_crs(25833)
centre = gpd.GeoSeries.from_xy([CENTRE_LONLAT[0]], [CENTRE_LONLAT[1]], crs=4326).to_crs(25833).iloc[0]
cl["x"], cl["y"] = clm.geometry.x.values, clm.geometry.y.values
cl["dist_km"] = np.hypot(cl.x - centre.x, cl.y - centre.y) / 1000

# recent sales only (2018+): a spatial price/m2 map must not pool 1988-2023 nominal prices,
# or cells fill with cheap 1990s sales and the choropleth shows time, not geography.
recent = cl[cl.date.dt.year >= 2018]
central = recent[recent.dist_km <= 3.5]
cq1, cq3 = central.ppm2.quantile(0.25), central.ppm2.quantile(0.75)
cf = 1.5 * (cq3 - cq1)
grid_pts = recent[(recent.dist_km <= SPAN_KM) & recent.ppm2.between(cq1 - cf, cq3 + cf)].copy()

# fishnet: snap each point to a cell, summarise, build cell polygons (EPSG:25833 -> 4326)
grid_pts["cx"] = np.floor(grid_pts.x / CELL_M).astype(int)
grid_pts["cy"] = np.floor(grid_pts.y / CELL_M).astype(int)
agg = grid_pts.groupby(["cx", "cy"]).agg(ppm2=("ppm2", "median"), n=("ppm2", "size")).reset_index()
agg = agg[agg.n >= MIN_N]
cells = gpd.GeoDataFrame(
    agg, geometry=[box(cx * CELL_M, cy * CELL_M, (cx + 1) * CELL_M, (cy + 1) * CELL_M)
                   for cx, cy in zip(agg.cx, agg.cy)], crs=25833).to_crs(4326)
cells["ppm2"] = cells.ppm2.round().astype(int)
cells["n"] = cells.n.astype(int)
cells[["ppm2", "n", "geometry"]].to_file(OUT / "gis_grid.geojson", driver="GeoJSON")

# the 12-month window sales, as points, for an overlay on the choropleth
win = grid_pts[(grid_pts.dist_km <= 3.5) & (grid_pts.date > pd.Timestamp("2021-02-02"))
               & (grid_pts.date <= pd.Timestamp("2022-02-02"))].copy()
pts = gpd.GeoDataFrame(
    {"ppm2": win.ppm2.round().astype(int), "type": win.type_en, "price": win.price.astype(int)},
    geometry=win.geometry.values, crs=4326)
pts.to_file(OUT / "gis_points.geojson", driver="GeoJSON")

# quantile breaks for the choropleth legend (5 bins), so the UI can label them
brk = [int(round(q)) for q in cells.ppm2.quantile([0, .2, .4, .6, .8, 1]).tolist()]
(OUT / "gis_meta.json").write_text(json.dumps({
    "centre": list(CENTRE_LONLAT), "cell_m": CELL_M, "min_n": MIN_N,
    "n_cells": len(cells), "n_points": len(pts), "ppm2_breaks": brk,
    "note": ("Median price/m2 per 400 m grid cell, single-dwelling open-market sales, cells with "
             "fewer than 3 sales hidden. Spatial aggregation after Qiusheng Wu, Intro to GIS Programming."),
    "source": "Geodata 'Matrikkelbygg_Salg' (public ArcGIS).",
}, ensure_ascii=False, indent=2))

print(f"grid cells: {len(cells)} (>= {MIN_N} sales) | 12-mo points: {len(pts)} | ppm2 breaks: {brk}")
print("cell ppm2 range:", int(cells.ppm2.min()), "-", int(cells.ppm2.max()))
