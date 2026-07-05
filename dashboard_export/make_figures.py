"""Phase 2 GIS figures for the site — DARK warm panels so sparse points read clearly.
The spatial price map is an interactive Leaflet map (js/viz.js); this produces:

  asker_price_vs_area.png — price vs living area, ZOOMED to the trend (luxury tail clipped)
  asker_outliers.png      — price/m² distribution by dwelling type (boxplots flag outliers)
"""
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ASSETS = Path("/home/apatshe/personal/housing/apatshe.github.io/assets")
ASSETS.mkdir(parents=True, exist_ok=True)

# Dark warm panel — light points pop, including sparse ones.
PANEL = "#241F1A"
INK = "#C9BCA3"
INK_SOFT = "#E6D8C2"
plt.rcParams.update({
    "font.family": "monospace", "font.size": 9,
    "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.edgecolor": "#4A3E30",
    "figure.facecolor": PANEL, "axes.facecolor": PANEL, "savefig.facecolor": PANEL,
})

TYPE_EN = {
    "Enebolig": "Detached",
    "Enebolig m/hybel/sokkelleil.": "Detached + unit",
    "Tomannsbolig, vertikaldelt": "Semi-detached",
    "Tomannsbolig, horisontaldelt": "Semi-detached",
    "Rekkehus": "Terraced",
    "Kjede/atriumhus": "Linked / atrium",
}

g = gpd.read_parquet("/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet")
g["price"] = pd.to_numeric(g["eiendomkjopesum"], errors="coerce")
g["bra"] = pd.to_numeric(g["bruksarealtilbolig"], errors="coerce")
g = g[(g["eiendomomsetningstype"] == "Fritt salg") & (g["price"] > 1e4)
      & (g["bra"] > 0) & (g["bygningstype"].isin(TYPE_EN))
      & (pd.to_numeric(g["antallboenheter"], errors="coerce") == 1)].copy()
g["ppm2"] = g["price"] / g["bra"]
g["type_en"] = g["bygningstype"].map(TYPE_EN)
g["year"] = pd.to_datetime(g["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year
lo, hi = g["ppm2"].quantile(0.02), g["ppm2"].quantile(0.98)
gz = g[g["ppm2"].between(lo, hi)]

# ---- Figure 1: price vs living area, zoomed to the trend ----
YMAX = 15  # million NOK; clip the luxury tail so the relationship is legible
fig, ax = plt.subplots(figsize=(6.6, 5.0))
d = gz[gz["bra"].between(20, 360)]
ax.scatter(d["bra"], d["price"] / 1e6, s=9, alpha=0.28, color="#CBB68A", linewidths=0)
bins = np.arange(20, 370, 30)
d = d.assign(b=pd.cut(d["bra"], bins))
med = d.groupby("b", observed=True)["price"].median() / 1e6
centers = [iv.mid for iv in med.index]
ax.plot(centers, med.values, color="#F0D9A8", lw=2.6, marker="o", ms=4, label="median by 30 m² band")
ax.set_xlim(20, 360); ax.set_ylim(0, YMAX)
ax.set_xlabel("Living area  BRA (m²)")
ax.set_ylabel("Sale price (million NOK)")
ax.grid(True, color=INK, alpha=0.10, lw=0.6)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
n_above = int((gz["price"] / 1e6 > YMAX).sum())
ax.text(0.985, 0.97, f"↑ {n_above} sales above {YMAX}M NOK not shown",
        transform=ax.transAxes, ha="right", va="top", fontsize=7.5, color=INK)
ax.legend(frameon=False, labelcolor=INK, loc="upper left")
ax.set_title("Asker · price vs living area (zoomed to the trend)", color=INK_SOFT, fontsize=11, pad=10, loc="left")
fig.tight_layout()
fig.savefig(ASSETS / "asker_price_vs_area.png", dpi=130, bbox_inches="tight")
plt.close(fig)

# ---- Figure 2: median price/m² by dwelling type (recent, robust to extremes) ----
order = ["Detached", "Detached + unit", "Semi-detached", "Terraced", "Linked / atrium"]
gg = g[g["year"] >= 2015].copy()
gg["ppm2k"] = gg["ppm2"] / 1000
lo2, hi2 = gg["ppm2k"].quantile(0.01), gg["ppm2k"].quantile(0.97)
gg = gg[gg["ppm2k"].between(lo2, hi2)]
rows = []
for t in order:
    s = gg.loc[gg["type_en"] == t, "ppm2k"]
    if len(s) >= 20:
        rows.append((t, s.median(), s.quantile(0.25), s.quantile(0.75)))
rows.sort(key=lambda r: r[1])
yy = list(range(len(rows)))
fig, ax = plt.subplots(figsize=(6.6, 4.4))
ax.hlines(yy, [r[2] for r in rows], [r[3] for r in rows], color="#8A5A36", lw=7, alpha=0.55)
ax.plot([r[1] for r in rows], yy, "o", color="#F0D9A8", ms=9, zorder=3)
for i, r in enumerate(rows):
    ax.text(r[3] + 1.5, i, f"{r[1]:.0f}k", va="center", color=INK, fontsize=9)
ax.set_yticks(yy); ax.set_yticklabels([r[0] for r in rows])
ax.set_ylim(-0.5, len(rows) - 0.5)
ax.set_xlim(0, max(r[3] for r in rows) * 1.2)
ax.set_xlabel("Price per m²  (1000 NOK, sales 2015 onward)")
ax.grid(True, axis="x", color=INK, alpha=0.10, lw=0.6)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.set_title("Asker · median price/m² by dwelling type", color=INK_SOFT, fontsize=11, pad=10, loc="left")
fig.tight_layout()
fig.savefig(ASSETS / "asker_price_by_type.png", dpi=130, bbox_inches="tight")
plt.close(fig)

for p in ["asker_price_vs_area.png", "asker_price_by_type.png"]:
    print(p, (ASSETS / p).stat().st_size // 1024, "KB")
print("rows:", len(g), "| above-view:", n_above)
