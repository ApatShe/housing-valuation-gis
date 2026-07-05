"""Prep script for the Asker (no-asker) OpenAVMKit locality.

Loads the raw Matrikkelen building/sales GeoParquet, precomputes every canonical
field OpenAVMKit needs (so settings.json needs no `calc` block), and writes a
clean GeoParquet to in/asker.parquet.

Run from anywhere with the repo venv:
    .venv/bin/python notebooks/pipeline/data/no-asker/prep_asker.py
"""

import os

import geopandas as gpd
import pandas as pd

SRC = "/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "in", "asker.parquet")
# Built by fetch_teig.py from the Geonorge "Matrikkelen - Eiendomskart Teig"
# WFS (CC BY 4.0): one row per (gardsnr, bruksnr, festenr) with summed teig
# area in m^2 (EPSG:25833).
TEIG = os.path.join(HERE, "teig_lot_area.parquet")

MIN_VALID_SALE_PRICE_NOK = 10_000
MIN_REAL_FOOTPRINT_SQM = 30
MIN_PLAUSIBLE_YEAR_BUILT = 1800
MAX_PLAUSIBLE_YEAR_BUILT = 2025

# NS-3457 1xx dwelling codes; the residential model-group filter uses the same
# set. Garages/annexes (181/182), cabins (161), and agricultural/commercial
# codes are excluded because they are not dwellings.
RESIDENTIAL_DWELLING_CODES = {111, 112, 121, 122, 131, 133, 136, 141, 142, 143, 144, 145, 146}


def compute_identity_and_sale_fields(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    out = gpd.GeoDataFrame(geometry=gdf.geometry, crs=gdf.crs)
    out["key"] = gdf["byggid"].astype("int64").astype(str)

    sale_date = pd.to_datetime(gdf["eiendomomsetningsdato"], unit="ms", errors="coerce")
    out["sale_date"] = sale_date.dt.strftime("%Y-%m-%d")
    out["sale_date"] = out["sale_date"].where(sale_date.notna(), None)

    out["sale_price"] = gdf["eiendomkjopesum"].astype("float64")

    # A single byggid can have multiple DISTINCT transactions on the same date
    # (different price/matrikkelenhet), so key + sale_date alone is not unique.
    # Append a per-(key, sale_date) sequence suffix; time adjustment indexes on
    # key_sale and requires it to be unique.
    out["key_sale"] = out["key"] + "_" + out["sale_date"].fillna("nosale")
    sequence_within_key_sale = out.groupby("key_sale").cumcount()
    out["key_sale"] = out["key_sale"] + "_" + sequence_within_key_sale.astype(str)
    return out


def compute_valid_sale(gdf: gpd.GeoDataFrame, out: gpd.GeoDataFrame) -> pd.Series:
    """valid_sale = arms-length, priced, and the primary building of its
    (matrikkelenhetid, sale_date, sale_price) group (max living area)."""
    is_arms_length = gdf["eiendomomsetningstype"].astype("string").eq("Fritt salg")
    is_priced = out["sale_price"].fillna(0) > MIN_VALID_SALE_PRICE_NOK
    is_candidate = is_arms_length & is_priced

    living_area = gdf["bruksarealtilbolig"].fillna(0).astype("float64")

    candidates = pd.DataFrame(
        {
            "matrikkelenhet_id": gdf["matrikkelenhetid"].values,
            "sale_date": out["sale_date"].values,
            "sale_price": out["sale_price"].values,
            "living_area": living_area.values,
            "is_candidate": is_candidate.values,
        }
    )
    candidates["is_primary"] = False
    only_candidates = candidates[candidates["is_candidate"]]
    if len(only_candidates) > 0:
        primary_index = only_candidates.groupby(
            ["matrikkelenhet_id", "sale_date", "sale_price"], dropna=False
        )["living_area"].idxmax()
        candidates.loc[primary_index, "is_primary"] = True

    return (candidates["is_candidate"] & candidates["is_primary"]).values


def compute_vacant_sale(gdf: gpd.GeoDataFrame, valid_sale: pd.Series) -> pd.Series:
    """A sale is vacant (no improvement) only when the building is not a
    residential dwelling type, or it has no living area AND a tiny footprint
    (genuinely no structure). A dwelling-type sale with a real footprint but
    missing living area is an improved sale, not vacant — treating any missing
    living area as vacant previously misclassified ~2,600 real dwelling sales."""
    is_dwelling = gdf["bygningstypekode"].isin(RESIDENTIAL_DWELLING_CODES)
    living_area = gdf["bruksarealtilbolig"].fillna(0).astype("float64")
    footprint = gdf["bebygdareal"].fillna(0).astype("float64")

    genuinely_vacant = (~is_dwelling) | ((living_area == 0) & (footprint < MIN_REAL_FOOTPRINT_SQM))
    return valid_sale & genuinely_vacant.values


def join_land_area(gdf: gpd.GeoDataFrame) -> tuple[pd.Series, pd.Series]:
    """Real cadastral lot area from the Geonorge Teig dataset, joined on the
    stable matrikkelnummer (gardsnr, bruksnr, festenr). Asker's old kommune id
    3025 vs. the WFS's current 3203 is ignored because gnr/bnr/festenr are
    stable within Asker regardless of the kommune id. Seksjonsnummer (condo
    section) is deliberately excluded from the key: every section of a
    building shares one physical teig, so all sections inherit the building's
    lot. Where no teig matches, fall back to the bebygdareal footprint proxy;
    land_area_is_real flags which rows got the real value."""
    footprint_proxy = gdf["bebygdareal"].astype("float64")
    if not os.path.exists(TEIG):
        print(f"WARNING: {TEIG} not found — using bebygdareal footprint proxy for "
              "all rows. Run fetch_teig.py first.")
        return footprint_proxy, pd.Series(False, index=gdf.index)

    teig = pd.read_parquet(TEIG)[["gardsnr", "bruksnr", "festenr", "lot_area_sqm"]]
    building_keys = pd.DataFrame(
        {
            "gardsnr": gdf["gardsnr"].astype("int64").values,
            "bruksnr": gdf["bruksnr"].astype("int64").values,
            "festenr": gdf["festenr"].fillna(0).astype("int64").values,
        }
    )
    joined = building_keys.merge(teig, on=["gardsnr", "bruksnr", "festenr"], how="left")
    real_lot_area = joined["lot_area_sqm"].astype("float64")
    has_real_lot_area = real_lot_area.notna()

    coverage_pct = float(has_real_lot_area.mean()) * 100.0
    print(f"Teig lot-area join: {int(has_real_lot_area.sum())}/{len(has_real_lot_area)} "
          f"rows got real cadastral area ({coverage_pct:.1f}%); "
          f"rest fall back to bebygdareal footprint proxy")

    # real_lot_area/has_real_lot_area come from a merge with a fresh default
    # index, not gdf's index — compare/assign by position (.values) rather
    # than by index label.
    land_area_sqm = real_lot_area.where(has_real_lot_area, footprint_proxy.values).values
    return (
        pd.Series(land_area_sqm, index=gdf.index),
        pd.Series(has_real_lot_area.values, index=gdf.index),
    )


def compute_year_built(gdf: gpd.GeoDataFrame) -> pd.Series:
    """forstedato ("first date" the building was registered/taken into use,
    epoch-ms) is ~51% populated; openavmkit derives bldg_age_years from this at
    clean time (missing/non-positive -> age 0), and bldg_age_years feeds the
    LightGBM ind_vars."""
    first_registered = pd.to_datetime(gdf["forstedato"], unit="ms", errors="coerce")
    year_built = first_registered.dt.year.astype("Float64")
    return year_built.where(
        (year_built >= MIN_PLAUSIBLE_YEAR_BUILT) & (year_built <= MAX_PLAUSIBLE_YEAR_BUILT),
        other=pd.NA,
    )


def print_summary(out: gpd.GeoDataFrame) -> None:
    print(f"Wrote {len(out)} rows to {OUT}")
    print(f"  valid_sale == True : {int(out['valid_sale'].sum())}")
    print(f"  vacant_sale == True: {int(out['vacant_sale'].sum())}")
    print(f"  rows with a sale_date: {out['sale_date'].notna().sum()}")
    priced = (out["sale_price"].fillna(0) > MIN_VALID_SALE_PRICE_NOK).sum()
    print(f"  rows with sale_price>{MIN_VALID_SALE_PRICE_NOK}: {int(priced)}")
    print(f"  rows with bldg_year_built: {int(out['bldg_year_built'].notna().sum())}")
    if out["land_area_is_real"].any():
        real_rows = out.loc[out["land_area_is_real"], "land_area_sqm"]
        n_real = int(out["land_area_is_real"].sum())
        print(f"  rows with REAL cadastral land_area_sqm: {n_real} "
              f"({n_real / len(out) * 100:.1f}%)")
        print(f"  median land_area_sqm (real rows): {real_rows.median():.0f}")


def main() -> None:
    gdf = gpd.read_parquet(SRC)
    print(f"Loaded {len(gdf)} raw building rows from {SRC}")
    print(f"CRS: {gdf.crs.to_epsg()}")

    out = compute_identity_and_sale_fields(gdf)
    out["valid_sale"] = compute_valid_sale(gdf, out)
    out["vacant_sale"] = compute_vacant_sale(gdf, out["valid_sale"])

    out["bldg_area_finished_sqm"] = gdf["bruksarealtilbolig"].fillna(0).astype("float64")
    out["land_area_sqm"], out["land_area_is_real"] = join_land_area(gdf)
    out["bldg_stories"] = gdf["antalletasjer"].astype("float64")
    out["bldg_units"] = gdf["antallboenheter"].astype("float64")
    out["bldg_type"] = gdf["bygningstype"].astype("string")
    out["bldg_type_kode"] = gdf["bygningstypekode"].astype("Int64")
    out["bldg_year_built"] = compute_year_built(gdf)
    out["address"] = gdf["kommunenavn"].astype("string")

    # Traceability fields, not used by the model.
    out["gardsnr"] = gdf["gardsnr"]
    out["bruksnr"] = gdf["bruksnr"]
    out["kommunenr"] = gdf["kommunenr"].astype("string")
    out["eiendomomsetningstype"] = gdf["eiendomomsetningstype"].astype("string")
    out["bygningstatus"] = gdf["bygningstatus"].astype("string")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.to_parquet(OUT)
    print_summary(out)


if __name__ == "__main__":
    main()
