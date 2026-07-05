"""Export an evEstimat-style dashboard JSON for one Asker property + REAL comparables.

Proper appraisal comps: same dwelling type, BRA within +-25%, sale within +-3 years, within 2 km,
nearest first. Comps-based estimate = median(comp price/m2) x subject BRA, shown vs the actual sale.
Plus an Omradescore-style location score from Bygg_Asker public hazard percentiles.
Writes apatshe.github.io/data/dashboard.json.
"""
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

SRC = Path("/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet")
OUT = Path("/home/apatshe/personal/housing/apatshe.github.io/data")
HAZARD_LAYER_URL = "https://services.arcgis.com/2JyTvMWQSnM2Vi8q/arcgis/rest/services/Bygg_Asker/FeatureServer/0"
HAZARD_PERCENTILE_FIELDS = "persentil_flom,persentil_skred,persentil_radon,persentil_brann"

DWELLING_TYPE_NORWEGIAN_TO_ENGLISH = {
    "Enebolig": "Detached",
    "Enebolig m/hybel/sokkelleil.": "Detached + unit",
    "Tomannsbolig, vertikaldelt": "Semi-detached",
    "Tomannsbolig, horisontaldelt": "Semi-detached",
    "Rekkehus": "Terraced",
    "Kjede/atriumhus": "Linked",
}
SINGLE_DWELLING_TYPES = list(DWELLING_TYPE_NORWEGIAN_TO_ENGLISH)

MIN_VALID_SALE_PRICE_NOK = 1e4
COMP_BRA_TOLERANCE = 0.25
COMP_SALE_YEAR_TOLERANCE_YEARS = 3
COMP_MAX_DISTANCE_M = 2000
COMP_MIN_COUNT_REQUIRED = 6
COMP_PRICE_OUTLIER_LOW_MULT = 0.6
COMP_PRICE_OUTLIER_HIGH_MULT = 1.7
OUTLIER_IQR_FENCE_MULT = 1.5

FOCUS_MIN_SALE_YEAR = 2019
FOCUS_DWELLING_TYPE = "Enebolig"
FOCUS_MIN_BRA = 110
FOCUS_MAX_BRA = 230


def load_clean_sales(src: Path) -> gpd.GeoDataFrame:
    """Single-dwelling, arms-length sales with a sane price/m², projected
    coordinates attached for distance calculations."""
    sales = gpd.read_parquet(src)
    sales["price"] = pd.to_numeric(sales["eiendomkjopesum"], errors="coerce")
    sales["bra"] = pd.to_numeric(sales["bruksarealtilbolig"], errors="coerce")
    sales["units"] = pd.to_numeric(sales["antallboenheter"], errors="coerce")
    sales["year"] = pd.to_datetime(sales["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year
    sales["regyear"] = pd.to_datetime(sales["forstedato"], unit="ms", errors="coerce").dt.year

    clean = sales[
        (sales.eiendomomsetningstype == "Fritt salg")
        & (sales.units == 1)
        & sales.bygningstype.isin(SINGLE_DWELLING_TYPES)
        & (sales.bra > 0)
        & (sales.price > MIN_VALID_SALE_PRICE_NOK)
    ].copy()
    clean["ppm2"] = clean.price / clean.bra
    low_cutoff, high_cutoff = clean.ppm2.quantile(0.01), clean.ppm2.quantile(0.99)
    clean = clean[clean.ppm2.between(low_cutoff, high_cutoff)].copy()

    projected = clean.to_crs(25833)
    clean["x"], clean["y"] = projected.geometry.x.values, projected.geometry.y.values
    return clean


def find_comparables(clean_sales: gpd.GeoDataFrame, subject_index) -> pd.DataFrame:
    subject = clean_sales.loc[subject_index]
    candidates = clean_sales[
        (clean_sales.index != subject_index)
        & (clean_sales.bygningstype == subject.bygningstype)
        & clean_sales.bra.between(subject.bra * (1 - COMP_BRA_TOLERANCE), subject.bra * (1 + COMP_BRA_TOLERANCE))
        & clean_sales.year.between(
            subject.year - COMP_SALE_YEAR_TOLERANCE_YEARS, subject.year + COMP_SALE_YEAR_TOLERANCE_YEARS
        )
    ]
    candidates = candidates.assign(
        dist=np.hypot(candidates.x - subject.x, candidates.y - subject.y)
    )
    candidates = candidates[candidates.dist <= COMP_MAX_DISTANCE_M]
    if len(candidates):  # drop gross price/m2 errors relative to the cohort (non-arms-length slips)
        median_ppm2 = candidates.ppm2.median()
        candidates = candidates[
            candidates.ppm2.between(
                COMP_PRICE_OUTLIER_LOW_MULT * median_ppm2, COMP_PRICE_OUTLIER_HIGH_MULT * median_ppm2
            )
        ]
    return candidates.sort_values("dist")


def select_focus_property(clean_sales: gpd.GeoDataFrame):
    """A recent detached home with a healthy, real comp set."""
    focus_candidates = clean_sales[
        (clean_sales.year >= FOCUS_MIN_SALE_YEAR)
        & (clean_sales.bygningstype == FOCUS_DWELLING_TYPE)
        & clean_sales.bra.between(FOCUS_MIN_BRA, FOCUS_MAX_BRA)
    ].sort_index()

    for candidate_index in focus_candidates.index:
        comps = find_comparables(clean_sales, candidate_index)
        if len(comps) >= COMP_MIN_COUNT_REQUIRED:
            return candidate_index, comps.head(COMP_MIN_COUNT_REQUIRED)
    raise RuntimeError("no focus property found with enough comparables")


def lonlat(clean_sales: gpd.GeoDataFrame, sale_index) -> list:
    geometry = clean_sales.loc[sale_index].geometry
    return [round(float(geometry.x), 5), round(float(geometry.y), 5)]


def format_address(clean_sales: gpd.GeoDataFrame, sale_index) -> str:
    row = clean_sales.loc[sale_index]
    return f"Asker · gnr {int(row.gardsnr)}/bnr {int(row.bruksnr)}"


def build_comp_row(clean_sales: gpd.GeoDataFrame, sale_index, role: str, distance_m=None) -> dict:
    row = clean_sales.loc[sale_index]
    return {
        "addr": format_address(clean_sales, sale_index),
        "type": DWELLING_TYPE_NORWEGIAN_TO_ENGLISH.get(row.bygningstype, row.bygningstype),
        "year": int(row.year),
        "price": int(row.price),
        "bra": int(row.bra),
        "ppm2": int(round(row.ppm2)),
        "dist_m": None if distance_m is None else int(round(distance_m)),
        "lonlat": lonlat(clean_sales, sale_index),
        "role": role,
    }


def flag_outlier_comp_rows(clean_sales: gpd.GeoDataFrame, comps: pd.DataFrame) -> list:
    lower_quartile, upper_quartile = comps.ppm2.quantile(0.25), comps.ppm2.quantile(0.75)
    iqr_fence = OUTLIER_IQR_FENCE_MULT * (upper_quartile - lower_quartile)
    rows = []
    for comp_index, comp in comps.iterrows():
        is_outlier = comp.ppm2 < lower_quartile - iqr_fence or comp.ppm2 > upper_quartile + iqr_fence
        rows.append(build_comp_row(clean_sales, comp_index, "review" if is_outlier else "comp", comp.dist))
    return rows


def fetch_hazard_percentiles(byggid: int) -> dict:
    """Bygg_Asker public hazard percentiles for one building (Omradescore proxy)."""
    try:
        query_url = (
            f"{HAZARD_LAYER_URL}/query?where=byggid={byggid}&outFields={HAZARD_PERCENTILE_FIELDS}&f=json"
        )
        request = urllib.request.Request(query_url, headers={"User-Agent": "x"})
        response_payload = json.loads(urllib.request.urlopen(request, timeout=40).read())
        if response_payload.get("features"):
            attributes = response_payload["features"][0]["attributes"]
            return {k: v for k, v in attributes.items() if k.startswith("persentil")}
        return {}
    except Exception as exc:
        return {"_err": str(exc)}


def compute_area_score(hazard_percentiles: dict):
    percentile_values = [v for v in hazard_percentiles.values() if isinstance(v, (int, float))]
    if not percentile_values:
        return None
    return int(round(100 - sum(percentile_values) / len(percentile_values)))


def build_dashboard(clean_sales: gpd.GeoDataFrame, focus_index, comps: pd.DataFrame) -> dict:
    focus = clean_sales.loc[focus_index]
    comp_rows = flag_outlier_comp_rows(clean_sales, comps)

    comp_ppm2 = comps.ppm2
    comps_estimate = int(round(comp_ppm2.median() * focus.bra))
    sale_price = int(focus.price)

    hazard_percentiles = fetch_hazard_percentiles(int(focus.byggid))
    area_score = compute_area_score(hazard_percentiles)

    return {
        "focus": {
            "addr": format_address(clean_sales, focus_index),
            "type": DWELLING_TYPE_NORWEGIAN_TO_ENGLISH.get(focus.bygningstype, focus.bygningstype),
            "bra": int(focus.bra),
            "lot": int(pd.to_numeric(focus.bebygdareal, errors="coerce") or 0),
            "floors": int(pd.to_numeric(focus.antalletasjer, errors="coerce") or 0),
            "units": int(focus.units),
            "reg_year": None if pd.isna(focus.regyear) else int(focus.regyear),
            "sale_price": sale_price,
            "sale_year": int(focus.year),
            "ppm2": int(round(focus.ppm2)),
            "lonlat": lonlat(clean_sales, focus_index),
            "comps_estimate": comps_estimate,
            "estimate_vs_sale_pct": round((comps_estimate / sale_price - 1) * 100, 1),
            "comp_ppm2_median": int(round(comp_ppm2.median())),
            "n_comps": len(comp_rows),
        },
        "comps": [build_comp_row(clean_sales, focus_index, "subject")] + comp_rows,
        "score": {
            "value": area_score,
            "max": 100,
            "label": "Area score",
            "note": "A stand-in for a location score: 100 minus the building's average natural-hazard "
                    "percentile (flood, landslide, radon, fire) from public Kartverket and Geodata layers. "
                    "Higher is calmer.",
            "flood": hazard_percentiles.get("persentil_flom"),
            "landslide": hazard_percentiles.get("persentil_skred"),
            "radon": hazard_percentiles.get("persentil_radon"),
            "fire": hazard_percentiles.get("persentil_brann"),
        },
        "source": "Geodata 'Matrikkelbygg_Salg' + 'Bygg_Asker' (public ArcGIS).",
    }


def main() -> None:
    clean_sales = load_clean_sales(SRC)
    focus_index, comps = select_focus_property(clean_sales)
    dashboard = build_dashboard(clean_sales, focus_index, comps)

    (OUT / "dashboard.json").write_text(json.dumps(dashboard, ensure_ascii=False, indent=2))

    focus = dashboard["focus"]
    print(f"focus: {focus['addr']} {focus['type']} | BRA {focus['bra']} | sale {focus['sale_price']} "
          f"| comps-est {focus['comps_estimate']} ({focus['estimate_vs_sale_pct']:+}% vs sale)")
    n_flagged = sum(1 for row in dashboard["comps"] if row["role"] == "review")
    print(f"comps: {focus['n_comps']} | flagged: {n_flagged} "
          f"| comp ppm2 median {focus['comp_ppm2_median']} | score {dashboard['score']['value']}")


if __name__ == "__main__":
    main()
