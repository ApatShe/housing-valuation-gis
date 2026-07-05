"""Phase 1 (part a): derive small, web-ready JSON for the portfolio site.

Two honest, SEPARATE stories (different sources/vintages — never merged into one chart):
  1. Tri-city median price/m² (Oslo/Bergen/Trondheim) — OsloMet 100m-grid aggregate, ~2016.
  2. Asker per-transaction dwellings (Geodata) — arms-length "Fritt salg", price/m² recent + by-year trend.

Outputs tiny JSON (a few KB) to apatshe.github.io/data/. Never copies raw licensed data.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

DATA = Path("/home/apatshe/personal/housing/data")
OUT = Path("/home/apatshe/personal/housing/apatshe.github.io/data")
OUT.mkdir(parents=True, exist_ok=True)


def kv_field(cols):
    return next(c for c in cols if "vadratmet" in c.lower())


def cnt_field(cols):
    return next((c for c in cols if "antal" in c.lower()), None)


# ---- 1. tri-city (OsloMet grid, ~2016) ----
cities = []
for city in ["oslo", "bergen", "trondheim"]:
    g = gpd.read_parquet(DATA / f"tricity_{city}.parquet")
    cols = [c for c in g.columns if c != "geometry"]
    kv = pd.to_numeric(g[kv_field(cols)], errors="coerce")
    kv = kv[kv > 0]
    cf = cnt_field(cols)
    cities.append({
        "city": city.capitalize(),
        "median_kr_m2": int(round(kv.median())),
        "p25": int(round(kv.quantile(0.25))),
        "p75": int(round(kv.quantile(0.75))),
        "cells": int(len(kv)),
        "transactions": int(pd.to_numeric(g[cf], errors="coerce").sum()) if cf else None,
    })
tricity = {
    "title": "Median residential price per m² by 100 m grid cell",
    "source": "OsloMet · Geodata (public ArcGIS) · cross-sectional ≈ 2016",
    "unit": "NOK/m²",
    "cities": cities,
}
(OUT / "city_prices.json").write_text(json.dumps(tricity, ensure_ascii=False, indent=2))

# ---- 2. Asker per-transaction (Geodata) ----
a = gpd.read_parquet(DATA / "matrikkelbygg_salg.parquet")
a["price"] = pd.to_numeric(a["eiendomkjopesum"], errors="coerce")
a["bra"] = pd.to_numeric(a["bruksarealtilbolig"], errors="coerce")
a["year"] = pd.to_datetime(a["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year
DWELL = ["Enebolig", "Enebolig m/hybel/sokkelleil.", "Tomannsbolig, vertikaldelt",
         "Tomannsbolig, horisontaldelt", "Rekkehus", "Kjede/atriumhus"]
fs = a[(a["eiendomomsetningstype"] == "Fritt salg") & (a["price"] > 10000)
       & (a["bra"] > 0) & (a["bygningstype"].isin(DWELL))
       & (pd.to_numeric(a["antallboenheter"], errors="coerce") == 1)].copy()
fs["ppm2"] = fs["price"] / fs["bra"]
lo, hi = fs["ppm2"].quantile(0.01), fs["ppm2"].quantile(0.99)
fs = fs[fs["ppm2"].between(lo, hi)]

by_year = (fs[fs["year"].between(2000, 2023)]
           .groupby("year")
           .agg(median_kr_m2=("ppm2", "median"), n=("ppm2", "size"))
           .reset_index())
by_year = by_year[by_year["n"] >= 15]
trend = [{"year": int(r.year), "median_kr_m2": int(round(r.median_kr_m2)), "n": int(r.n)}
         for r in by_year.itertuples()]
recent = fs[fs["year"] >= 2018]
g0, g1 = trend[0], trend[-1]
yrs = max(g1["year"] - g0["year"], 1)
asker = {
    "title": "Asker residential price per m²",
    "source": "Geodata 'Matrikkelbygg_Salg' (public ArcGIS) · single-dwelling sales · 1988–2023",
    "unit": "NOK/m²",
    "n_total": int(len(fs)),
    "median_recent_2018_2023": int(round(recent["ppm2"].median())),
    "median_all": int(round(fs["ppm2"].median())),
    "growth": {
        "from_year": g0["year"], "to_year": g1["year"],
        "multiple": round(g1["median_kr_m2"] / g0["median_kr_m2"], 1),
        "cagr_pct": round(((g1["median_kr_m2"] / g0["median_kr_m2"]) ** (1 / yrs) - 1) * 100, 1),
    },
    "trend": trend,
}
(OUT / "asker_prices.json").write_text(json.dumps(asker, ensure_ascii=False, indent=2))

# ---- 2b. Asker points for the interactive map (lon, lat, price/m²) ----
pts = [[round(geom.x, 5), round(geom.y, 5), int(round(p))]
       for geom, p in zip(fs.geometry, fs["ppm2"]) if geom is not None and p == p]
(OUT / "asker_points.json").write_text(json.dumps(
    {"unit": "NOK/m²", "source": asker["source"], "points": pts}, ensure_ascii=False))

# ---- 3. mass-appraisal model: separating land value from the selling price ----
# Purpose framing first. The goal is mass appraisal: decomposing a property's
# price into LAND value vs BUILDING (improvement) value, so a property tax can
# fall on the land rather than on what someone built. Accuracy of the value
# model is the supporting "how good is it so far" check, not the headline.
#
# HONESTY NOTE (verified against the openavmkit outputs on 2026-06-30):
# this Asker run trained a single TOTAL-value model only (MRA + LightGBM
# median ensemble over the residential group). It did NOT yet run a separate
# vacant/land model, so there are no per-parcel land-value estimates in the
# output (universe.parquet has market_value but no land_value/impr_value, and
# there is no vacant model group). Land area, a land horizontal-equity ID and
# land spatial-lag features already feed the value model; the land/buildings
# split is the pipeline's next step, not a number we have computed. The copy
# below therefore frames the split as the purpose and the capability, and does
# NOT claim a land percentage we did not measure.
model = {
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
    "honest": ("Right on average, not yet consistent per home; the separate land model is the next step."),
}
(OUT / "model_scorecard.json").write_text(json.dumps(model, ensure_ascii=False, indent=2))

print("=== tri-city (NOK/m2, ~2016 grid) ===")
for c in cities:
    print(f"  {c['city']:10s} median {c['median_kr_m2']:>7,}  (p25 {c['p25']:,} / p75 {c['p75']:,})  "
          f"cells {c['cells']:,}  tx {c['transactions']:,}")
print(f"\n=== Asker (per-transaction) ===")
print(f"  n={asker['n_total']:,}  median(all) {asker['median_all']:,}  median(2018-23) {asker['median_recent_2018_2023']:,} NOK/m2")
print(f"  trend years: {trend[0]['year']}..{trend[-1]['year']} ({len(trend)} pts)")
print(f"\nwrote: {[p.name for p in OUT.glob('*.json')]} -> {OUT}")
for p in OUT.glob("*.json"):
    print(f"  {p.name}: {p.stat().st_size} bytes")
