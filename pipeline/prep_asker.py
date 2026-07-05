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
# Real cadastral lot area per matrikkelnummer, built by fetch_teig.py from the
# Geonorge "Matrikkelen - Eiendomskart Teig" WFS (CC BY 4.0). One row per
# (gardsnr, bruksnr, festenr) with summed teig area in m^2 (EPSG:25833).
TEIG = os.path.join(HERE, "teig_lot_area.parquet")


def main() -> None:
    gdf = gpd.read_parquet(SRC)
    print(f"Loaded {len(gdf)} raw building rows from {SRC}")
    print(f"CRS: {gdf.crs.to_epsg()}")

    out = gpd.GeoDataFrame(geometry=gdf.geometry, crs=gdf.crs)

    # --- Identity ---
    out["key"] = gdf["byggid"].astype("int64").astype(str)

    # --- Sale date (epoch-ms -> YYYY-MM-DD string, None where missing) ---
    sale_dt = pd.to_datetime(gdf["eiendomomsetningsdato"], unit="ms", errors="coerce")
    out["sale_date"] = sale_dt.dt.strftime("%Y-%m-%d")
    out["sale_date"] = out["sale_date"].where(sale_dt.notna(), None)

    # --- Sale price ---
    out["sale_price"] = gdf["eiendomkjopesum"].astype("float64")

    # key_sale = key + "_" + sale_date (only meaningful for sales).
    # A single byggid can have multiple DISTINCT transactions on the same date
    # (different price/matrikkelenhet), so key + sale_date is not unique on its
    # own. Append a per-(key, sale_date) sequence suffix to guarantee uniqueness
    # of each transaction record (required: time adjustment indexes on key_sale).
    out["key_sale"] = out["key"] + "_" + out["sale_date"].fillna("nosale")
    seq = out.groupby("key_sale").cumcount()
    out["key_sale"] = out["key_sale"] + "_" + seq.astype(str)

    # --- valid_sale ---
    # arms-length AND price>10000 AND primary building of its
    # (matrikkelenhetid, sale_date, sale_price) group (= max living area).
    arms = gdf["eiendomomsetningstype"].astype("string").eq("Fritt salg")
    priced = out["sale_price"].fillna(0) > 10000
    candidate = arms & priced

    # bruksarealtilbolig (living area) drives the "primary building" choice.
    living = gdf["bruksarealtilbolig"].fillna(0).astype("float64")
    footprint = gdf["bebygdareal"].fillna(0).astype("float64")

    # Residential dwelling building-type codes (NS-3457 1xx dwellings). These are
    # the same codes the residential model-group filter uses. Garages/annexes
    # (181/182), cabins (161), agricultural/commercial etc. are NOT dwellings.
    RES_DWELLING_KODES = {111, 112, 121, 122, 131, 133, 136, 141, 142, 143, 144, 145, 146}
    kode = gdf["bygningstypekode"]
    is_dwelling = kode.isin(RES_DWELLING_KODES)

    work = pd.DataFrame(
        {
            "menhet": gdf["matrikkelenhetid"].values,
            "sdate": out["sale_date"].values,
            "sprice": out["sale_price"].values,
            "living": living.values,
            "candidate": candidate.values,
        }
    )
    # Among candidate rows, pick the row with max living area per
    # (matrikkelenhetid, sale_date, sale_price) group as the primary.
    work["is_primary"] = False
    cand = work[work["candidate"]].copy()
    if len(cand) > 0:
        idx_primary = cand.groupby(
            ["menhet", "sdate", "sprice"], dropna=False
        )["living"].idxmax()
        work.loc[idx_primary, "is_primary"] = True

    out["valid_sale"] = (work["candidate"] & work["is_primary"]).values

    # --- vacant_sale: genuine no-dwelling sale only ---
    # The old logic (valid & living==0) wrongly flagged ~2,600 residential
    # dwelling sales as vacant whenever bruksarealtilbolig was simply missing
    # (median price ~3.35M NOK, median footprint ~134 m²). A sale is vacant
    # (no improvement) only when EITHER the building is not a residential
    # dwelling type (garage/annex/cabin/etc.), OR it has no living area AND a
    # tiny footprint (< 30 m², i.e. genuinely no real structure). Dwelling-type
    # sales with a real footprint but missing living area are improved sales.
    genuinely_vacant = (~is_dwelling) | ((living == 0) & (footprint < 30))
    out["vacant_sale"] = out["valid_sale"] & genuinely_vacant.values

    # --- Building / land characteristics ---
    out["bldg_area_finished_sqm"] = living.astype("float64")

    # land_area_sqm: REAL cadastral lot area from the Geonorge Teig dataset, joined
    # on the stable matrikkelnummer (gardsnr, bruksnr, festenr); the old Asker
    # kommune 3025 vs the WFS's new 3203 is ignored because gnr/bnr/festenr are
    # stable within Asker. Seksjonsnummer (condo sections) is NOT part of the key:
    # every section of a building shares one physical teig, so all sections inherit
    # the building's lot. Where no teig matches (~0.6%), fall back to the bebygdareal
    # building-footprint proxy. land_area_is_real flags which rows got real area.
    footprint_proxy = gdf["bebygdareal"].astype("float64")
    if os.path.exists(TEIG):
        teig = pd.read_parquet(TEIG)[["gardsnr", "bruksnr", "festenr", "lot_area_sqm"]]
        join = pd.DataFrame(
            {
                "gardsnr": gdf["gardsnr"].astype("int64").values,
                "bruksnr": gdf["bruksnr"].astype("int64").values,
                "festenr": gdf["festenr"].fillna(0).astype("int64").values,
            }
        )
        joined = join.merge(teig, on=["gardsnr", "bruksnr", "festenr"], how="left")
        real_lot = joined["lot_area_sqm"].astype("float64")
        is_real = real_lot.notna()
        out["land_area_sqm"] = real_lot.where(is_real, footprint_proxy).values
        out["land_area_is_real"] = is_real.values
        cov = float(is_real.mean()) * 100.0
        print(f"Teig lot-area join: {int(is_real.sum())}/{len(is_real)} "
              f"rows got real cadastral area ({cov:.1f}%); "
              f"rest fall back to bebygdareal footprint proxy")
    else:
        out["land_area_sqm"] = footprint_proxy  # footprint proxy (no Teig file)
        out["land_area_is_real"] = False
        print(f"WARNING: {TEIG} not found — using bebygdareal footprint proxy for "
              "all rows. Run fetch_teig.py first.")

    out["bldg_stories"] = gdf["antalletasjer"].astype("float64")
    out["bldg_units"] = gdf["antallboenheter"].astype("float64")
    out["bldg_type"] = gdf["bygningstype"].astype("string")
    out["bldg_type_kode"] = gdf["bygningstypekode"].astype("Int64")
    # Year built derived from forstedato ("first date" the building was first
    # registered/taken into use; epoch-ms). ~51% populated, valid range
    # 1900-2023. Leave NaN where absent; openavmkit derives bldg_age_years at
    # clean time (NaN/<=0 -> age 0 via _do_enrich_year_built, then zero-filled),
    # and bldg_age_years is added to the LightGBM ind_vars.
    forste_dt = pd.to_datetime(gdf["forstedato"], unit="ms", errors="coerce")
    yb = forste_dt.dt.year.astype("Float64")
    # Guard against implausible years (epoch artefacts); keep 1800-current only.
    yb = yb.where((yb >= 1800) & (yb <= 2025), other=pd.NA)
    out["bldg_year_built"] = yb
    out["address"] = gdf["kommunenavn"].astype("string")

    # --- Traceability fields ---
    out["gardsnr"] = gdf["gardsnr"]
    out["bruksnr"] = gdf["bruksnr"]
    out["kommunenr"] = gdf["kommunenr"].astype("string")
    out["eiendomomsetningstype"] = gdf["eiendomomsetningstype"].astype("string")
    out["bygningstatus"] = gdf["bygningstatus"].astype("string")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.to_parquet(OUT)

    n_valid = int(out["valid_sale"].sum())
    n_vacant = int(out["vacant_sale"].sum())
    print(f"Wrote {len(out)} rows to {OUT}")
    print(f"  valid_sale == True : {n_valid}")
    print(f"  vacant_sale == True: {n_vacant}")
    print(f"  rows with a sale_date: {out['sale_date'].notna().sum()}")
    print(f"  rows with sale_price>10000: {int((out['sale_price'].fillna(0)>10000).sum())}")
    print(f"  rows with bldg_year_built: {int(out['bldg_year_built'].notna().sum())}")
    if "land_area_is_real" in out:
        n_real = int(out["land_area_is_real"].sum())
        print(f"  rows with REAL cadastral land_area_sqm: {n_real} "
              f"({n_real / len(out) * 100:.1f}%)")
        print(f"  median land_area_sqm (real rows): "
              f"{out.loc[out['land_area_is_real'], 'land_area_sqm'].median():.0f}")


if __name__ == "__main__":
    main()
