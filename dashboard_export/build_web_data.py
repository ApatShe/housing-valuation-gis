"""Phase 1 (part a): derive small, web-ready JSON for the portfolio site.

Two honest, SEPARATE stories (different sources/vintages — never merged into one chart):
  1. Tri-city median price/m² (Oslo/Bergen/Trondheim) — OsloMet 100m-grid aggregate, ~2016.
  2. Asker per-transaction dwellings (Geodata) — arms-length "Fritt salg", price/m² recent + by-year trend.

Outputs tiny JSON (a few KB) to apatshe.github.io/data/. Never copies raw licensed data.
"""
import json
from pathlib import Path

import pandas as pd
import geopandas as gpd

DATA = Path("/home/apatshe/personal/housing/data")
OUT = Path("/home/apatshe/personal/housing/apatshe.github.io/data")
OUT.mkdir(parents=True, exist_ok=True)

TRICITY_CITIES = ["oslo", "bergen", "trondheim"]
SINGLE_DWELLING_TYPES = [
    "Enebolig", "Enebolig m/hybel/sokkelleil.", "Tomannsbolig, vertikaldelt",
    "Tomannsbolig, horisontaldelt", "Rekkehus", "Kjede/atriumhus",
]
MIN_VALID_SALE_PRICE_NOK = 10_000
TREND_YEAR_RANGE = (2000, 2023)
MIN_SALES_PER_TREND_YEAR = 15
RECENT_TREND_START_YEAR = 2018

# The scorecard below reports the total-value model only (MRA + LightGBM
# median ensemble). A separate land/vacant model, needed for an actual
# land-vs-building split, has not been run yet — verified against the
# openavmkit outputs on 2026-06-30. The copy frames the land/building split
# as the pipeline's purpose and next step, not a number already measured.
MODEL_SCORECARD = {
    "title": "openavmkit mass appraisal, separating land from buildings (Asker, residential)",
    "summary": ("An end-to-end IAAO mass-appraisal pipeline that splits a property's price into "
                "land value vs building value, the basis for a land-value tax."),
    "holdout_median_ratio": 1.04,
    "report_median_ratio": 2.95,
    "cod_trimmed": 49,
    "iaao_cod_target": 15,
    "pe10": 15.3,
    "pe20": 27.2,
    "eaa_pe10_target": 50,
    "models": ["MRA", "LightGBM", "ensemble"],
    "honest": "Right on average, not yet consistent per home; the separate land model is the next step.",
}


def find_price_per_sqm_field(columns) -> str:
    return next(c for c in columns if "vadratmet" in c.lower())


def find_transaction_count_field(columns):
    return next((c for c in columns if "antal" in c.lower()), None)


def build_tricity_summary() -> dict:
    cities = []
    for city in TRICITY_CITIES:
        grid = gpd.read_parquet(DATA / f"tricity_{city}.parquet")
        columns = [c for c in grid.columns if c != "geometry"]
        price_per_sqm = pd.to_numeric(grid[find_price_per_sqm_field(columns)], errors="coerce")
        price_per_sqm = price_per_sqm[price_per_sqm > 0]
        count_field = find_transaction_count_field(columns)
        cities.append({
            "city": city.capitalize(),
            "median_kr_m2": int(round(price_per_sqm.median())),
            "p25": int(round(price_per_sqm.quantile(0.25))),
            "p75": int(round(price_per_sqm.quantile(0.75))),
            "cells": int(len(price_per_sqm)),
            "transactions": int(pd.to_numeric(grid[count_field], errors="coerce").sum()) if count_field else None,
        })
    return {
        "title": "Median residential price per m² by 100 m grid cell",
        "source": "OsloMet · Geodata (public ArcGIS) · cross-sectional ≈ 2016",
        "unit": "NOK/m²",
        "cities": cities,
    }


def load_asker_single_dwelling_sales() -> gpd.GeoDataFrame:
    sales = gpd.read_parquet(DATA / "matrikkelbygg_salg.parquet")
    sales["price"] = pd.to_numeric(sales["eiendomkjopesum"], errors="coerce")
    sales["bra"] = pd.to_numeric(sales["bruksarealtilbolig"], errors="coerce")
    sales["year"] = pd.to_datetime(sales["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year

    clean = sales[
        (sales["eiendomomsetningstype"] == "Fritt salg")
        & (sales["price"] > MIN_VALID_SALE_PRICE_NOK)
        & (sales["bra"] > 0)
        & (sales["bygningstype"].isin(SINGLE_DWELLING_TYPES))
        & (pd.to_numeric(sales["antallboenheter"], errors="coerce") == 1)
    ].copy()
    clean["ppm2"] = clean["price"] / clean["bra"]
    low_cutoff, high_cutoff = clean["ppm2"].quantile(0.01), clean["ppm2"].quantile(0.99)
    return clean[clean["ppm2"].between(low_cutoff, high_cutoff)]


def build_yearly_trend(asker_sales: gpd.GeoDataFrame) -> list:
    by_year = (
        asker_sales[asker_sales["year"].between(*TREND_YEAR_RANGE)]
        .groupby("year")
        .agg(median_kr_m2=("ppm2", "median"), n=("ppm2", "size"))
        .reset_index()
    )
    by_year = by_year[by_year["n"] >= MIN_SALES_PER_TREND_YEAR]
    return [
        {"year": int(row.year), "median_kr_m2": int(round(row.median_kr_m2)), "n": int(row.n)}
        for row in by_year.itertuples()
    ]


def build_asker_summary(asker_sales: gpd.GeoDataFrame, trend: list) -> dict:
    recent = asker_sales[asker_sales["year"] >= RECENT_TREND_START_YEAR]
    first_year, last_year = trend[0], trend[-1]
    span_years = max(last_year["year"] - first_year["year"], 1)
    growth_multiple = last_year["median_kr_m2"] / first_year["median_kr_m2"]
    return {
        "title": "Asker residential price per m²",
        "source": "Geodata 'Matrikkelbygg_Salg' (public ArcGIS) · single-dwelling sales · 1988–2023",
        "unit": "NOK/m²",
        "n_total": int(len(asker_sales)),
        "median_recent_2018_2023": int(round(recent["ppm2"].median())),
        "median_all": int(round(asker_sales["ppm2"].median())),
        "growth": {
            "from_year": first_year["year"],
            "to_year": last_year["year"],
            "multiple": round(growth_multiple, 1),
            "cagr_pct": round((growth_multiple ** (1 / span_years) - 1) * 100, 1),
        },
        "trend": trend,
    }


def build_asker_map_points(asker_sales: gpd.GeoDataFrame, source_label: str) -> dict:
    points = [
        [round(geometry.x, 5), round(geometry.y, 5), int(round(price_per_sqm))]
        for geometry, price_per_sqm in zip(asker_sales.geometry, asker_sales["ppm2"])
        if geometry is not None and price_per_sqm == price_per_sqm  # excludes NaN
    ]
    return {"unit": "NOK/m²", "source": source_label, "points": points}


def main() -> None:
    tricity = build_tricity_summary()
    (OUT / "city_prices.json").write_text(json.dumps(tricity, ensure_ascii=False, indent=2))

    asker_sales = load_asker_single_dwelling_sales()
    trend = build_yearly_trend(asker_sales)
    asker = build_asker_summary(asker_sales, trend)
    (OUT / "asker_prices.json").write_text(json.dumps(asker, ensure_ascii=False, indent=2))

    map_points = build_asker_map_points(asker_sales, asker["source"])
    (OUT / "asker_points.json").write_text(json.dumps(map_points, ensure_ascii=False))

    (OUT / "model_scorecard.json").write_text(json.dumps(MODEL_SCORECARD, ensure_ascii=False, indent=2))

    print("=== tri-city (NOK/m2, ~2016 grid) ===")
    for city in tricity["cities"]:
        print(f"  {city['city']:10s} median {city['median_kr_m2']:>7,}  "
              f"(p25 {city['p25']:,} / p75 {city['p75']:,})  "
              f"cells {city['cells']:,}  tx {city['transactions']:,}")
    print("\n=== Asker (per-transaction) ===")
    print(f"  n={asker['n_total']:,}  median(all) {asker['median_all']:,}  "
          f"median(2018-23) {asker['median_recent_2018_2023']:,} NOK/m2")
    print(f"  trend years: {trend[0]['year']}..{trend[-1]['year']} ({len(trend)} pts)")
    print(f"\nwrote: {[p.name for p in OUT.glob('*.json')]} -> {OUT}")
    for path in OUT.glob("*.json"):
        print(f"  {path.name}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
