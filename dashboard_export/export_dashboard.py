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
BYGG = "https://services.arcgis.com/2JyTvMWQSnM2Vi8q/arcgis/rest/services/Bygg_Asker/FeatureServer/0"
TYPE_EN = {"Enebolig": "Detached", "Enebolig m/hybel/sokkelleil.": "Detached + unit",
           "Tomannsbolig, vertikaldelt": "Semi-detached", "Tomannsbolig, horisontaldelt": "Semi-detached",
           "Rekkehus": "Terraced", "Kjede/atriumhus": "Linked"}
DWELL = list(TYPE_EN)

g = gpd.read_parquet(SRC)
g["price"] = pd.to_numeric(g["eiendomkjopesum"], errors="coerce")
g["bra"] = pd.to_numeric(g["bruksarealtilbolig"], errors="coerce")
g["units"] = pd.to_numeric(g["antallboenheter"], errors="coerce")
g["year"] = pd.to_datetime(g["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year
g["regyear"] = pd.to_datetime(g["forstedato"], unit="ms", errors="coerce").dt.year
cl = g[(g.eiendomomsetningstype == "Fritt salg") & (g.units == 1) & g.bygningstype.isin(DWELL)
       & (g.bra > 0) & (g.price > 1e4)].copy()
cl["ppm2"] = cl.price / cl.bra
lo, hi = cl.ppm2.quantile(0.01), cl.ppm2.quantile(0.99)
cl = cl[cl.ppm2.between(lo, hi)].copy()
clm = cl.to_crs(25833)
cl["x"], cl["y"] = clm.geometry.x.values, clm.geometry.y.values


def comps_for(i):
    r = cl.loc[i]
    c = cl[(cl.index != i) & (cl.bygningstype == r.bygningstype)
           & cl.bra.between(r.bra * 0.75, r.bra * 1.25) & cl.year.between(r.year - 3, r.year + 3)]
    c = c.assign(dist=np.hypot(c.x - r.x, c.y - r.y))
    c = c[c.dist <= 2000]
    if len(c):  # drop gross price/m2 errors relative to the cohort (non-arms-length slips)
        m = c.ppm2.median()
        c = c[c.ppm2.between(0.6 * m, 1.7 * m)]
    return c.sort_values("dist")


# focus = a recent detached home with a healthy, real comp set
cand = cl[(cl.year >= 2019) & (cl.bygningstype == "Enebolig") & cl.bra.between(110, 230)].sort_index()
focus_idx, comps = None, None
for i in cand.index:
    c = comps_for(i)
    if len(c) >= 6:
        focus_idx, comps = i, c.head(6)
        break
focus = cl.loc[focus_idx]


def ll(i):
    geom = cl.loc[i].geometry
    return [round(float(geom.x), 5), round(float(geom.y), 5)]


def addr(i):
    r = cl.loc[i]
    return f"Asker · gnr {int(r.gardsnr)}/bnr {int(r.bruksnr)}"


def rowdict(i, role, dist=None):
    r = cl.loc[i]
    return {"addr": addr(i), "type": TYPE_EN.get(r.bygningstype, r.bygningstype), "year": int(r.year),
            "price": int(r.price), "bra": int(r.bra), "ppm2": int(round(r.ppm2)),
            "dist_m": None if dist is None else int(round(dist)), "lonlat": ll(i), "role": role}


comp_ppm2 = comps.ppm2
q1, q3 = comp_ppm2.quantile(0.25), comp_ppm2.quantile(0.75)
fence = 1.5 * (q3 - q1)
comp_rows = []
for i, row in comps.iterrows():
    flagged = row.ppm2 < q1 - fence or row.ppm2 > q3 + fence
    d = rowdict(i, "review" if flagged else "comp", row.dist)
    comp_rows.append(d)

est = int(round(comp_ppm2.median() * focus.bra))
sale = int(focus.price)

# Bygg_Asker risk percentiles for the focus property (Omradescore proxy)
risk = {}
try:
    fld = "persentil_flom,persentil_skred,persentil_radon,persentil_brann"
    u = f"{BYGG}/query?where=byggid={int(focus.byggid)}&outFields={fld}&f=json"
    d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "x"}), timeout=40).read())
    if d.get("features"):
        risk = {k: v for k, v in d["features"][0]["attributes"].items() if k.startswith("persentil")}
except Exception as e:
    risk = {"_err": str(e)}
comp_pcts = [v for v in risk.values() if isinstance(v, (int, float))]
safety = int(round(100 - sum(comp_pcts) / len(comp_pcts))) if comp_pcts else None

dash = {
    "focus": {
        "addr": addr(focus_idx), "type": TYPE_EN.get(focus.bygningstype, focus.bygningstype),
        "bra": int(focus.bra), "lot": int(pd.to_numeric(focus.bebygdareal, errors="coerce") or 0),
        "floors": int(pd.to_numeric(focus.antalletasjer, errors="coerce") or 0), "units": int(focus.units),
        "reg_year": None if pd.isna(focus.regyear) else int(focus.regyear),
        "sale_price": sale, "sale_year": int(focus.year), "ppm2": int(round(focus.ppm2)),
        "lonlat": ll(focus_idx),
        "comps_estimate": est, "estimate_vs_sale_pct": round((est / sale - 1) * 100, 1),
        "comp_ppm2_median": int(round(comp_ppm2.median())), "n_comps": len(comp_rows),
    },
    "comps": [rowdict(focus_idx, "subject")] + comp_rows,
    "score": {
        "value": safety, "max": 100, "label": "Area score",
        "note": "A stand-in for a location score: 100 minus the building's average natural-hazard percentile (flood, landslide, radon, fire) from public Kartverket and Geodata layers. Higher is calmer.",
        "flood": risk.get("persentil_flom"), "landslide": risk.get("persentil_skred"),
        "radon": risk.get("persentil_radon"), "fire": risk.get("persentil_brann"),
    },
    "source": "Geodata 'Matrikkelbygg_Salg' + 'Bygg_Asker' (public ArcGIS).",
}
(OUT / "dashboard.json").write_text(json.dumps(dash, ensure_ascii=False, indent=2))
print("focus:", dash["focus"]["addr"], focus["bygningstype"], "BRA", dash["focus"]["bra"],
      "| sale", sale, "| comps-est", est, f"({dash['focus']['estimate_vs_sale_pct']:+}% vs sale)")
print("comps:", len(comp_rows), "| flagged:", sum(1 for r in comp_rows if r["role"] == "review"),
      "| comp ppm2 median", dash["focus"]["comp_ppm2_median"], "| score", safety)
