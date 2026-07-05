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

TYPE_EN = {
    "Enebolig": "Detached", "Enebolig m/hybel/sokkelleil.": "Detached + unit",
    "Tomannsbolig, vertikaldelt": "Semi-detached", "Tomannsbolig, horisontaldelt": "Semi-detached",
    "Rekkehus": "Terraced", "Kjede/atriumhus": "Linked",
}
DWELL = list(TYPE_EN)

g = gpd.read_parquet(SRC)
g["price"] = pd.to_numeric(g["eiendomkjopesum"], errors="coerce")
g["bra"] = pd.to_numeric(g["bruksarealtilbolig"], errors="coerce")
g["units"] = pd.to_numeric(g["antallboenheter"], errors="coerce")
g["year"] = pd.to_datetime(g["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year


def row(r, keep, reason):
    return {
        "type": TYPE_EN.get(r["bygningstype"], (r["bygningstype"] or "?")[:18]),
        "bra": None if pd.isna(r["bra"]) else int(r["bra"]),
        "price_mnok": None if pd.isna(r["price"]) else round(r["price"] / 1e6, 2),
        "sale_type": r["eiendomomsetningstype"] or "(none)",
        "units": None if pd.isna(r["units"]) else int(r["units"]),
        "year": None if pd.isna(r["year"]) else int(r["year"]),
        "keep": bool(keep), "reason": reason,
    }


# ---- raw rows: keepers + each failure mode ----
raw = []
keepers = g[(g.eiendomomsetningstype == "Fritt salg") & (g.units == 1) & g.bygningstype.isin(DWELL)
            & (g.bra > 0) & (g.price > 1e5) & (g.year >= 2018)].sort_values("year")
for _, r in keepers.head(4).iterrows():
    raw.append(row(r, True, "open-market single dwelling"))


def add_first(cond, reason):
    sub = g[cond]
    if len(sub):
        raw.append(row(sub.iloc[0], False, reason))


add_first((g.eiendomomsetningstype == "Skifteoppgjør") & (g.bra > 0), "estate settlement, not open-market")
add_first(g.eiendomomsetningstype == "Gave", "a gift, not a real sale")
add_first((g.units > 1) & (g.eiendomomsetningstype == "Fritt salg") & (g.bra > 0), "multi-unit block: price covers many homes")
add_first((g.eiendomomsetningstype == "Fritt salg") & (g.bra == 0) & g.bygningstype.isin(DWELL), "no living area recorded")
(OUT / "avm_raw_rows.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1))

# ---- cleaned points ----
cl = g[(g.eiendomomsetningstype == "Fritt salg") & (g.units == 1) & g.bygningstype.isin(DWELL)
       & (g.bra > 0) & (g.price > 1e4)].copy()
cl["ppm2"] = cl.price / cl.bra
lo, hi = cl.ppm2.quantile(0.01), cl.ppm2.quantile(0.99)
cl = cl[cl.ppm2.between(lo, hi)].copy()
pts = [[round(geom.x, 5), round(geom.y, 5), int(round(p))] for geom, p in zip(cl.geometry, cl.ppm2)]
(OUT / "avm_points.json").write_text(json.dumps({"unit": "NOK/m²", "points": pts}, ensure_ascii=False))

# ---- comparables cluster + outlier (recent, so they are time-comparable) ----
rec = cl[cl.year >= 2018].copy()
rec_m = rec.to_crs(25833)
rec["x"] = rec_m.geometry.x.values
rec["y"] = rec_m.geometry.y.values
rec["cx"] = (rec.x // 500).astype(int)
rec["cy"] = (rec.y // 500).astype(int)

best = None
for zmin in (2.2, 1.9, 1.6):
    for (cx, cy), grp in rec.groupby(["cx", "cy"]):
        if len(grp) < 12:
            continue
        med, sd = grp.ppm2.median(), grp.ppm2.std()
        if not sd or sd != sd:
            continue
        z = (grp.ppm2 - med) / sd
        oid = z.abs().idxmax()
        if abs(z.loc[oid]) < zmin:
            continue
        inl = grp[z.abs() < 0.8]
        if len(inl) < 6:
            continue
        if best is None or len(grp) > best[0]:
            best = (len(grp), grp, inl, oid)
    if best:
        break

assert best, "no suitable cluster found"
_, grp, inl, oid = best


def ll(idx):
    geom = cl.loc[idx].geometry
    return [round(geom.x, 5), round(geom.y, 5), int(round(cl.loc[idx].ppm2))]


# target = inlier closest to the inlier centroid; comps = up to 7 inliers
cxm, cym = grp.loc[inl.index, "x"].mean(), grp.loc[inl.index, "y"].mean()
inl = inl.assign(d=np.hypot(grp.loc[inl.index, "x"] - cxm, grp.loc[inl.index, "y"] - cym)).sort_values("d")
comps_idx = list(inl.index[:7])
target_idx = comps_idx[0]
med = float(grp.ppm2.median())
out_ppm2 = float(cl.loc[oid].ppm2)
cluster = {
    "unit": "NOK/m²",
    "center": [round(float(cl.loc[target_idx].geometry.x), 5), round(float(cl.loc[target_idx].geometry.y), 5)],
    "target": ll(target_idx),
    "comps": [ll(i) for i in comps_idx if i != target_idx],
    "outlier": ll(oid),
    "neighbourhood_median": int(round(med)),
    "outlier_pct_above": int(round((out_ppm2 / med - 1) * 100)),
}
(OUT / "avm_cluster.json").write_text(json.dumps(cluster, ensure_ascii=False, indent=1))

print("raw rows:", len(raw), "(keep:", sum(r["keep"] for r in raw), ")")
print("cleaned points:", len(pts))
print("cluster: median", cluster["neighbourhood_median"], "NOK/m² | comps", len(cluster["comps"]),
      "| outlier", cluster["outlier"][2], f"({cluster['outlier_pct_above']:+d}% vs median)")
print("wrote ->", OUT)
