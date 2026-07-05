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
CENTRE_LONLAT = (10.435, 59.833)   # Asker sentrum / Trekanten
RADIUS_KM = 3.5
TYPE_EN = {"Enebolig": "Detached", "Enebolig m/hybel/sokkelleil.": "Detached + unit",
           "Tomannsbolig, vertikaldelt": "Semi-detached", "Tomannsbolig, horisontaldelt": "Semi-detached",
           "Rekkehus": "Terraced", "Kjede/atriumhus": "Linked"}
DWELL = list(TYPE_EN)

g = gpd.read_parquet(SRC)
g["price"] = pd.to_numeric(g["eiendomkjopesum"], errors="coerce")
g["bra"] = pd.to_numeric(g["bruksarealtilbolig"], errors="coerce")
g["units"] = pd.to_numeric(g["antallboenheter"], errors="coerce")
g["date"] = pd.to_datetime(g["eiendomomsetningsdato"], unit="ms", errors="coerce")
cl = g[(g.eiendomomsetningstype == "Fritt salg") & (g.units == 1) & g.bygningstype.isin(DWELL)
       & (g.bra > 0) & (g.price > 1e4) & g.date.notna()].copy()
cl["ppm2"] = cl.price / cl.bra
lo, hi = cl.ppm2.quantile(0.01), cl.ppm2.quantile(0.99)
cl = cl[cl.ppm2.between(lo, hi)].copy()
cl["type_en"] = cl.bygningstype.map(TYPE_EN)

# central Asker: distance from sentrum in metres (EPSG:25833)
centre = gpd.GeoSeries.from_xy([CENTRE_LONLAT[0]], [CENTRE_LONLAT[1]], crs=4326).to_crs(25833).iloc[0]
clm = cl.to_crs(25833)
cl["dist_km"] = np.hypot(clm.geometry.x - centre.x, clm.geometry.y - centre.y) / 1000
central = cl[cl.dist_km <= RADIUS_KM].sort_values("date").copy()
# re-trim within the (pricier) central cohort with a 1.5xIQR fence: the global 1-99% fence
# leaves local outliers, e.g. tiny mis-registered-BRA homes that print 180k-440k NOK/m2.
cq1, cq3 = central.ppm2.quantile(0.25), central.ppm2.quantile(0.75)
cf = 1.5 * (cq3 - cq1)
central = central[central.ppm2.between(cq1 - cf, cq3 + cf)].copy()

# busiest recent rolling 12-month window (end >= 2017)
ends = central[central.date.dt.year >= 2017].date
best = None
for end in ends:
    w = central[(central.date > end - pd.Timedelta(days=365)) & (central.date <= end)]
    if best is None or len(w) > best[0]:
        best = (len(w), end, w)
_, end, win = best
start = end - pd.Timedelta(days=365)


def dist(s):
    s = s.dropna()
    return {"max": int(s.max()), "p75": int(round(s.quantile(0.75))), "mean": int(round(s.mean())),
            "p25": int(round(s.quantile(0.25))), "min": int(s.min())}


types = []
for t in ["Detached", "Semi-detached", "Terraced", "Linked"]:
    sub = win[win.type_en == t]
    if len(sub) >= 5:
        types.append({"type": t, "sold": int(len(sub)),
                      "price_mean": int(round(sub.price.mean())), "ppm2_mean": int(round(sub.ppm2.mean())),
                      "price": dist(sub.price), "ppm2": dist(sub.ppm2)})

analyse = {
    "title": "Central Asker, a representative 12 months",
    "area": "Within 3.5 km of Asker sentrum",
    "window": f"{start.date()} to {end.date()}",
    "synthetic_note": ("A representative 12-month window from the 1988-2023 record (our data is not live), "
                       "single-dwelling sales only. Listings, days on market and asking-vs-sold need FINN "
                       "data we do not have, so they are omitted; apartments are excluded (multi-unit area)."),
    "sold": int(len(win)),
    "price": dist(win.price),
    "ppm2": dist(win.ppm2),
    "by_type": types,
    "source": "Geodata 'Matrikkelbygg_Salg' (public ArcGIS).",
}
(OUT / "analyse.json").write_text(json.dumps(analyse, ensure_ascii=False, indent=2))

print(f"central sales total: {len(central)} | best 12-mo window {start.date()}..{end.date()} : {len(win)} sold")
print("by year (central):", central.groupby(central.date.dt.year).size().tail(8).to_dict())
print("overall price:", analyse["price"], "\noverall ppm2:", analyse["ppm2"])
for t in types:
    print(f"  {t['type']:13} sold {t['sold']:3}  price~{t['price_mean']:,}  ppm2~{t['ppm2_mean']:,}")
