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
    sales = gpd.read_parquet(DATA)
    sales["price"] = pd.to_numeric(sales["eiendomkjopesum"], errors="coerce")
    sales["sale_date"] = pd.to_datetime(sales["eiendomomsetningsdato"], unit="ms", errors="coerce")
    sales["sale_year"] = sales["sale_date"].dt.year
    sales["bra_bolig"] = pd.to_numeric(sales["bruksarealtilbolig"], errors="coerce")

    # arms-length ("Fritt salg") sales with a real price
    sales = sales[(sales["eiendomomsetningstype"] == "Fritt salg") & (sales["price"] > 10_000)].copy()

    # collapse multiple buildings on one property -> keep the one with the largest dwelling area
    sales = (sales.sort_values("bra_bolig", ascending=False)
             .drop_duplicates(subset=["matrikkelenhetid", "eiendomomsetningsdato", "eiendomkjopesum"]))

    if dwelling_only:
        sales = sales[sales["bygningstype"].isin(DWELLINGS)].copy()

    if clip_pct:
        low_cutoff, high_cutoff = sales["price"].quantile(clip_pct[0]), sales["price"].quantile(clip_pct[1])
        sales = sales[sales["price"].between(low_cutoff, high_cutoff)].copy()

    sales["price_mnok"] = sales["price"] / 1e6
    sales["price_per_m2"] = np.where(sales["bra_bolig"] > 0, sales["price"] / sales["bra_bolig"], np.nan)
    return sales.reset_index(drop=True)


if __name__ == "__main__":
    sales = load_sales()
    print(f"residential arms-length sales: {len(sales)}")
    print(f"price MNOK: median {sales['price_mnok'].median():.2f} | "
          f"year {int(sales['sale_year'].min())}-{int(sales['sale_year'].max())}")
