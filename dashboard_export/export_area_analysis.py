"""Synthetic "siste 12 måneder" market analysis for CENTRAL Asker (evEstimat 'Analyse' style).

Our data is 1988-2023, so we pick the busiest recent rolling 12-month window and label it as a
representative window (not literally the trailing 12 months). Central Asker = within RADIUS_KM of
Asker sentrum. Single-dwelling types only (apartments excluded: multi-unit BRA). Listing-derived
columns (days on market, asking-price deviation, listings) are omitted: no FINN data.
Writes apatshe.github.io/data/analyse.json.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

SRC = Path("/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet")
OUT = Path("/home/apatshe/personal/housing/apatshe.github.io/data")
CENTRE_LONLAT = (10.435, 59.833)  # Asker sentrum / Trekanten
RADIUS_KM = 3.5
MIN_VALID_SALE_PRICE_NOK = 1e4
OUTLIER_IQR_FENCE_MULT = 1.5
WINDOW_MIN_END_YEAR = 2017
WINDOW_LENGTH_DAYS = 365
MIN_DWELLING_TYPE_SAMPLE = 5
DWELLING_TYPES_REPORTED = ["Detached", "Semi-detached", "Terraced", "Linked"]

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
        & (sales.price > MIN_VALID_SALE_PRICE_NOK)
        & sales.date.notna()
    ].copy()
    clean["ppm2"] = clean.price / clean.bra
    low_cutoff, high_cutoff = clean.ppm2.quantile(0.01), clean.ppm2.quantile(0.99)
    clean = clean[clean.ppm2.between(low_cutoff, high_cutoff)].copy()
    clean["type_en"] = clean.bygningstype.map(DWELLING_TYPE_NORWEGIAN_TO_ENGLISH)
    return clean


def restrict_to_central_asker(clean_sales: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    centre = (
        gpd.GeoSeries.from_xy([CENTRE_LONLAT[0]], [CENTRE_LONLAT[1]], crs=4326).to_crs(25833).iloc[0]
    )
    projected = clean_sales.to_crs(25833)
    clean_sales = clean_sales.copy()
    clean_sales["dist_km"] = np.hypot(projected.geometry.x - centre.x, projected.geometry.y - centre.y) / 1000
    central = clean_sales[clean_sales.dist_km <= RADIUS_KM].sort_values("date").copy()

    # Re-trim within the (pricier) central cohort with an IQR fence: the global
    # 1-99% fence leaves local outliers, e.g. tiny mis-registered-BRA homes
    # that print 180k-440k NOK/m2.
    lower_quartile, upper_quartile = central.ppm2.quantile(0.25), central.ppm2.quantile(0.75)
    fence = OUTLIER_IQR_FENCE_MULT * (upper_quartile - lower_quartile)
    return central[central.ppm2.between(lower_quartile - fence, upper_quartile + fence)].copy()


def find_busiest_recent_window(central: gpd.GeoDataFrame):
    """The busiest rolling 12-month window ending in WINDOW_MIN_END_YEAR or later."""
    candidate_ends = central[central.date.dt.year >= WINDOW_MIN_END_YEAR].date
    best_count, best_end, best_window = -1, None, None
    for window_end in candidate_ends:
        window_start = window_end - pd.Timedelta(days=WINDOW_LENGTH_DAYS)
        window = central[(central.date > window_start) & (central.date <= window_end)]
        if len(window) > best_count:
            best_count, best_end, best_window = len(window), window_end, window
    if best_end is None or best_window is None:
        raise RuntimeError("no 12-month window found with any sales")
    return best_end - pd.Timedelta(days=WINDOW_LENGTH_DAYS), best_end, best_window


def summarize_distribution(values: pd.Series) -> dict:
    values = values.dropna()
    return {
        "max": int(values.max()),
        "p75": int(round(values.quantile(0.75))),
        "mean": int(round(values.mean())),
        "p25": int(round(values.quantile(0.25))),
        "min": int(values.min()),
    }


def summarize_by_dwelling_type(window: gpd.GeoDataFrame) -> list:
    summaries = []
    for dwelling_type in DWELLING_TYPES_REPORTED:
        sales_of_type = window[window.type_en == dwelling_type]
        if len(sales_of_type) < MIN_DWELLING_TYPE_SAMPLE:
            continue
        summaries.append({
            "type": dwelling_type,
            "sold": int(len(sales_of_type)),
            "price_mean": int(round(sales_of_type.price.mean())),
            "ppm2_mean": int(round(sales_of_type.ppm2.mean())),
            "price": summarize_distribution(sales_of_type.price),
            "ppm2": summarize_distribution(sales_of_type.ppm2),
        })
    return summaries


def main() -> None:
    clean_sales = load_clean_sales(SRC)
    central = restrict_to_central_asker(clean_sales)
    start, end, window = find_busiest_recent_window(central)
    by_type = summarize_by_dwelling_type(window)

    analysis = {
        "title": "Central Asker, a representative 12 months",
        "area": f"Within {RADIUS_KM} km of Asker sentrum",
        "window": f"{start.date()} to {end.date()}",
        "synthetic_note": (
            "A representative 12-month window from the 1988-2023 record (our data is not live), "
            "single-dwelling sales only. Listings, days on market and asking-vs-sold need FINN "
            "data we do not have, so they are omitted; apartments are excluded (multi-unit area)."
        ),
        "sold": int(len(window)),
        "price": summarize_distribution(window.price),
        "ppm2": summarize_distribution(window.ppm2),
        "by_type": by_type,
        "source": "Geodata 'Matrikkelbygg_Salg' (public ArcGIS).",
    }
    (OUT / "analyse.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2))

    print(f"central sales total: {len(central)} | best 12-mo window {start.date()}..{end.date()} "
          f": {len(window)} sold")
    print("by year (central):", central.groupby(central.date.dt.year).size().tail(8).to_dict())
    print("overall price:", analysis["price"], "\noverall ppm2:", analysis["ppm2"])
    for type_summary in by_type:
        print(f"  {type_summary['type']:13} sold {type_summary['sold']:3}  "
              f"price~{type_summary['price_mean']:,}  ppm2~{type_summary['ppm2_mean']:,}")


if __name__ == "__main__":
    main()
