"""Shared loader: clean arms-length residential sales from the Asker Matrikkel scrape.

Source: /home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet
(scraped from the NTNU GeomapMatrikkel / Matrikkelbygg_Salg ArcGIS layer — see ../notes/).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

DATA = Path("/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet")
OUT = Path("/home/apatshe/personal/housing/gis-viz/outputs")

# Residential dwelling types (exclude garages/annexes, commercial, agricultural, cabins)
DWELLINGS = [
    "Enebolig",
    "Enebolig m/hybel/sokkelleil.",
    "Tomannsbolig, vertikaldelt",
    "Tomannsbolig, horisontaldelt",
    "Rekkehus",
    "Kjede/atriumhus",
]


def load_sales(dwelling_only=True, clip_pct=(0.01, 0.99)):
    """Return a GeoDataFrame of arms-length residential sales, one row per (property, sale)."""
    g = gpd.read_parquet(DATA)
    g["price"] = pd.to_numeric(g["eiendomkjopesum"], errors="coerce")
    g["sale_date"] = pd.to_datetime(g["eiendomomsetningsdato"], unit="ms", errors="coerce")
    g["sale_year"] = g["sale_date"].dt.year
    g["bra_bolig"] = pd.to_numeric(g["bruksarealtilbolig"], errors="coerce")

    # arms-length ("Fritt salg") sales with a real price
    g = g[(g["eiendomomsetningstype"] == "Fritt salg") & (g["price"] > 10_000)].copy()

    # collapse multiple buildings on one property -> keep the one with the largest dwelling area
    g = (g.sort_values("bra_bolig", ascending=False)
           .drop_duplicates(subset=["matrikkelenhetid", "eiendomomsetningsdato", "eiendomkjopesum"]))

    if dwelling_only:
        g = g[g["bygningstype"].isin(DWELLINGS)].copy()

    if clip_pct:
        lo, hi = g["price"].quantile(clip_pct[0]), g["price"].quantile(clip_pct[1])
        g = g[g["price"].between(lo, hi)].copy()

    g["price_mnok"] = g["price"] / 1e6
    g["price_per_m2"] = np.where(g["bra_bolig"] > 0, g["price"] / g["bra_bolig"], np.nan)
    return g.reset_index(drop=True)


if __name__ == "__main__":
    g = load_sales()
    print(f"residential arms-length sales: {len(g)}")
    print(f"price MNOK: median {g['price_mnok'].median():.2f} | year {int(g['sale_year'].min())}-{int(g['sale_year'].max())}")
