"""Export small JSON for the Manim 'Asker AVM data story' into the manim project.

  avm_raw_rows.json  - ~9 representative raw rows (mix of keepers + rows the cleaning drops)
  avm_points.json    - cleaned single-dwelling arms-length sales (lon, lat, price/m²)
  avm_cluster.json   - one real neighbourhood: target + comparable sales + a nearby outlier
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

SRC = Path("/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet")
OUT = Path("/home/apatshe/personal/manim/scenes/data")
OUT.mkdir(parents=True, exist_ok=True)

DWELLING_TYPE_NORWEGIAN_TO_ENGLISH = {
    "Enebolig": "Detached",
    "Enebolig m/hybel/sokkelleil.": "Detached + unit",
    "Tomannsbolig, vertikaldelt": "Semi-detached",
    "Tomannsbolig, horisontaldelt": "Semi-detached",
    "Rekkehus": "Terraced",
    "Kjede/atriumhus": "Linked",
}
SINGLE_DWELLING_TYPES = list(DWELLING_TYPE_NORWEGIAN_TO_ENGLISH)

RAW_ROWS_MIN_PRICE = 1e5
RAW_ROWS_MIN_YEAR = 2018
RAW_ROWS_KEEPER_COUNT = 4
MIN_VALID_SALE_PRICE_NOK = 1e4

CLUSTER_RECENT_MIN_YEAR = 2018
CLUSTER_GRID_CELL_SIZE_M = 500
CLUSTER_MIN_GROUP_SIZE = 12
CLUSTER_OUTLIER_Z_THRESHOLDS = (2.2, 1.9, 1.6)
CLUSTER_INLIER_MAX_Z = 0.8
CLUSTER_MIN_INLIERS = 6
CLUSTER_MAX_COMPS = 7


def load_raw_sales(src: Path) -> gpd.GeoDataFrame:
    sales = gpd.read_parquet(src)
    sales["price"] = pd.to_numeric(sales["eiendomkjopesum"], errors="coerce")
    sales["bra"] = pd.to_numeric(sales["bruksarealtilbolig"], errors="coerce")
    sales["units"] = pd.to_numeric(sales["antallboenheter"], errors="coerce")
    sales["year"] = pd.to_datetime(sales["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year
    return sales


def summarize_raw_row(record, keep: bool, reason: str) -> dict:
    return {
        "type": DWELLING_TYPE_NORWEGIAN_TO_ENGLISH.get(
            record["bygningstype"], (record["bygningstype"] or "?")[:18]
        ),
        "bra": None if pd.isna(record["bra"]) else int(record["bra"]),
        "price_mnok": None if pd.isna(record["price"]) else round(record["price"] / 1e6, 2),
        "sale_type": record["eiendomomsetningstype"] or "(none)",
        "units": None if pd.isna(record["units"]) else int(record["units"]),
        "year": None if pd.isna(record["year"]) else int(record["year"]),
        "keep": bool(keep),
        "reason": reason,
    }


def build_raw_rows(sales: gpd.GeoDataFrame) -> list:
    """Representative keepers plus one example of each cleaning-rejection reason."""
    keepers = sales[
        (sales.eiendomomsetningstype == "Fritt salg")
        & (sales.units == 1)
        & sales.bygningstype.isin(SINGLE_DWELLING_TYPES)
        & (sales.bra > 0)
        & (sales.price > RAW_ROWS_MIN_PRICE)
        & (sales.year >= RAW_ROWS_MIN_YEAR)
    ].sort_values("year")

    raw_rows = [
        summarize_raw_row(record, True, "open-market single dwelling")
        for _, record in keepers.head(RAW_ROWS_KEEPER_COUNT).iterrows()
    ]

    def add_first_matching(condition, reason: str) -> None:
        matches = sales[condition]
        if len(matches):
            raw_rows.append(summarize_raw_row(matches.iloc[0], False, reason))

    add_first_matching(
        (sales.eiendomomsetningstype == "Skifteoppgjør") & (sales.bra > 0),
        "estate settlement, not open-market",
    )
    add_first_matching(sales.eiendomomsetningstype == "Gave", "a gift, not a real sale")
    add_first_matching(
        (sales.units > 1) & (sales.eiendomomsetningstype == "Fritt salg") & (sales.bra > 0),
        "multi-unit block: price covers many homes",
    )
    add_first_matching(
        (sales.eiendomomsetningstype == "Fritt salg") & (sales.bra == 0) & sales.bygningstype.isin(SINGLE_DWELLING_TYPES),
        "no living area recorded",
    )
    return raw_rows


def build_cleaned_sales(sales: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    clean = sales[
        (sales.eiendomomsetningstype == "Fritt salg")
        & (sales.units == 1)
        & sales.bygningstype.isin(SINGLE_DWELLING_TYPES)
        & (sales.bra > 0)
        & (sales.price > MIN_VALID_SALE_PRICE_NOK)
    ].copy()
    clean["ppm2"] = clean.price / clean.bra
    low_cutoff, high_cutoff = clean.ppm2.quantile(0.01), clean.ppm2.quantile(0.99)
    return clean[clean.ppm2.between(low_cutoff, high_cutoff)].copy()


def build_map_points(clean_sales: gpd.GeoDataFrame) -> list:
    return [
        [round(geometry.x, 5), round(geometry.y, 5), int(round(price_per_sqm))]
        for geometry, price_per_sqm in zip(clean_sales.geometry, clean_sales.ppm2)
    ]


def find_neighbourhood_cluster(clean_sales: gpd.GeoDataFrame):
    """Find a real neighbourhood grid cell with a large, tight group of comparable
    sales plus one genuine outlier, for the Manim "comps vs. outlier" scene.

    Tries progressively looser outlier z-score thresholds; at each threshold, picks
    the largest qualifying grid cell across the whole city rather than the first one
    found, so the demo cluster is as visually rich as the data allows."""
    recent = clean_sales[clean_sales.year >= CLUSTER_RECENT_MIN_YEAR].copy()
    projected = recent.to_crs(25833)
    recent["x"] = projected.geometry.x.values
    recent["y"] = projected.geometry.y.values
    recent["cell_x"] = (recent.x // CLUSTER_GRID_CELL_SIZE_M).astype(int)
    recent["cell_y"] = (recent.y // CLUSTER_GRID_CELL_SIZE_M).astype(int)

    for z_threshold in CLUSTER_OUTLIER_Z_THRESHOLDS:
        best_group_size, best_group, best_inliers, best_outlier_index = -1, None, None, None
        for _, group in recent.groupby(["cell_x", "cell_y"]):
            if len(group) < CLUSTER_MIN_GROUP_SIZE:
                continue
            median_ppm2, std_ppm2 = group.ppm2.median(), group.ppm2.std()
            if not std_ppm2 or std_ppm2 != std_ppm2:  # zero or NaN std
                continue
            z_scores = (group.ppm2 - median_ppm2) / std_ppm2
            outlier_index = z_scores.abs().idxmax()
            if abs(z_scores.loc[outlier_index]) < z_threshold:
                continue
            inliers = group[z_scores.abs() < CLUSTER_INLIER_MAX_Z]
            if len(inliers) < CLUSTER_MIN_INLIERS:
                continue
            if len(group) > best_group_size:
                best_group_size, best_group, best_inliers, best_outlier_index = (
                    len(group), group, inliers, outlier_index
                )
        if best_group is not None:
            return best_group, best_inliers, best_outlier_index

    raise RuntimeError("no suitable cluster found")


def build_cluster_json(clean_sales: gpd.GeoDataFrame, group: pd.DataFrame, inliers: pd.DataFrame, outlier_index) -> dict:
    def lonlat_ppm2(sale_index):
        geometry = clean_sales.loc[sale_index].geometry
        return [round(geometry.x, 5), round(geometry.y, 5), int(round(clean_sales.loc[sale_index].ppm2))]

    # Target = the inlier closest to the inlier centroid; comps = up to CLUSTER_MAX_COMPS inliers.
    centroid_x = group.loc[inliers.index, "x"].mean()
    centroid_y = group.loc[inliers.index, "y"].mean()
    inliers = inliers.assign(
        dist_to_centroid=np.hypot(group.loc[inliers.index, "x"] - centroid_x, group.loc[inliers.index, "y"] - centroid_y)
    ).sort_values("dist_to_centroid")
    comp_indices = list(inliers.index[:CLUSTER_MAX_COMPS])
    target_index = comp_indices[0]

    neighbourhood_median = float(group.ppm2.median())
    outlier_ppm2 = float(clean_sales.loc[outlier_index].ppm2)
    return {
        "unit": "NOK/m²",
        "center": [
            round(float(clean_sales.loc[target_index].geometry.x), 5),
            round(float(clean_sales.loc[target_index].geometry.y), 5),
        ],
        "target": lonlat_ppm2(target_index),
        "comps": [lonlat_ppm2(i) for i in comp_indices if i != target_index],
        "outlier": lonlat_ppm2(outlier_index),
        "neighbourhood_median": int(round(neighbourhood_median)),
        "outlier_pct_above": int(round((outlier_ppm2 / neighbourhood_median - 1) * 100)),
    }


def main() -> None:
    sales = load_raw_sales(SRC)

    raw_rows = build_raw_rows(sales)
    (OUT / "avm_raw_rows.json").write_text(json.dumps(raw_rows, ensure_ascii=False, indent=1))

    clean_sales = build_cleaned_sales(sales)
    map_points = build_map_points(clean_sales)
    (OUT / "avm_points.json").write_text(json.dumps({"unit": "NOK/m²", "points": map_points}, ensure_ascii=False))

    group, inliers, outlier_index = find_neighbourhood_cluster(clean_sales)
    cluster = build_cluster_json(clean_sales, group, inliers, outlier_index)
    (OUT / "avm_cluster.json").write_text(json.dumps(cluster, ensure_ascii=False, indent=1))

    print("raw rows:", len(raw_rows), "(keep:", sum(row["keep"] for row in raw_rows), ")")
    print("cleaned points:", len(map_points))
    print("cluster: median", cluster["neighbourhood_median"], "NOK/m² | comps", len(cluster["comps"]),
          "| outlier", cluster["outlier"][2], f"({cluster['outlier_pct_above']:+d}% vs median)")
    print("wrote ->", OUT)


if __name__ == "__main__":
    main()
