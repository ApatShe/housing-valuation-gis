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

SRC = Path("/home/apatshe/personal/housing/data/matrikkelbygg_salg.parquet")
ASSETS = Path("/home/apatshe/personal/housing/apatshe.github.io/assets")
ASSETS.mkdir(parents=True, exist_ok=True)

# Dark warm panel — light points pop, including sparse ones.
PANEL_COLOR = "#241F1A"
INK_COLOR = "#C9BCA3"
INK_SOFT_COLOR = "#E6D8C2"
plt.rcParams.update({
    "font.family": "monospace", "font.size": 9,
    "text.color": INK_COLOR, "axes.labelcolor": INK_COLOR, "xtick.color": INK_COLOR, "ytick.color": INK_COLOR,
    "axes.edgecolor": "#4A3E30",
    "figure.facecolor": PANEL_COLOR, "axes.facecolor": PANEL_COLOR, "savefig.facecolor": PANEL_COLOR,
})

DWELLING_TYPE_NORWEGIAN_TO_ENGLISH = {
    "Enebolig": "Detached",
    "Enebolig m/hybel/sokkelleil.": "Detached + unit",
    "Tomannsbolig, vertikaldelt": "Semi-detached",
    "Tomannsbolig, horisontaldelt": "Semi-detached",
    "Rekkehus": "Terraced",
    "Kjede/atriumhus": "Linked / atrium",
}
DWELLING_TYPE_DISPLAY_ORDER = ["Detached", "Detached + unit", "Semi-detached", "Terraced", "Linked / atrium"]

PRICE_VS_AREA_YMAX_MNOK = 15  # clip the luxury tail so the relationship is legible
PRICE_VS_AREA_BRA_RANGE = (20, 360)
PRICE_VS_AREA_BAND_WIDTH_SQM = 30

BY_TYPE_MIN_YEAR = 2015
BY_TYPE_MIN_SAMPLE = 20


def load_clean_sales(src: Path) -> gpd.GeoDataFrame:
    sales = gpd.read_parquet(src)
    sales["price"] = pd.to_numeric(sales["eiendomkjopesum"], errors="coerce")
    sales["bra"] = pd.to_numeric(sales["bruksarealtilbolig"], errors="coerce")
    sales = sales[
        (sales["eiendomomsetningstype"] == "Fritt salg")
        & (sales["price"] > 1e4)
        & (sales["bra"] > 0)
        & (sales["bygningstype"].isin(DWELLING_TYPE_NORWEGIAN_TO_ENGLISH))
        & (pd.to_numeric(sales["antallboenheter"], errors="coerce") == 1)
    ].copy()
    sales["ppm2"] = sales["price"] / sales["bra"]
    sales["type_en"] = sales["bygningstype"].map(DWELLING_TYPE_NORWEGIAN_TO_ENGLISH)
    sales["year"] = pd.to_datetime(sales["eiendomomsetningsdato"], unit="ms", errors="coerce").dt.year
    return sales


def plot_price_vs_area(sales: gpd.GeoDataFrame, ppm2_low_cutoff: float, ppm2_high_cutoff: float, out_path: Path) -> int:
    """Scatter + median trend line of sale price vs. living area, zoomed to
    PRICE_VS_AREA_YMAX_MNOK. Returns the count of sales above that cutoff."""
    trimmed = sales[sales["ppm2"].between(ppm2_low_cutoff, ppm2_high_cutoff)]
    n_above_view = int((trimmed["price"] / 1e6 > PRICE_VS_AREA_YMAX_MNOK).sum())

    plot_data = trimmed[trimmed["bra"].between(*PRICE_VS_AREA_BRA_RANGE)]
    fig, ax = plt.subplots(figsize=(6.6, 5.0))
    ax.scatter(plot_data["bra"], plot_data["price"] / 1e6, s=9, alpha=0.28, color="#CBB68A", linewidths=0)

    bra_bands = pd.cut(plot_data["bra"], np.arange(*PRICE_VS_AREA_BRA_RANGE, PRICE_VS_AREA_BAND_WIDTH_SQM))
    median_by_band = plot_data.groupby(bra_bands, observed=True)["price"].median() / 1e6
    band_centers = [interval.mid for interval in median_by_band.index]
    ax.plot(band_centers, median_by_band.values, color="#F0D9A8", lw=2.6, marker="o", ms=4,
            label=f"median by {PRICE_VS_AREA_BAND_WIDTH_SQM} m² band")

    ax.set_xlim(*PRICE_VS_AREA_BRA_RANGE)
    ax.set_ylim(0, PRICE_VS_AREA_YMAX_MNOK)
    ax.set_xlabel("Living area  BRA (m²)")
    ax.set_ylabel("Sale price (million NOK)")
    ax.grid(True, color=INK_COLOR, alpha=0.10, lw=0.6)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.text(0.985, 0.97, f"↑ {n_above_view} sales above {PRICE_VS_AREA_YMAX_MNOK}M NOK not shown",
            transform=ax.transAxes, ha="right", va="top", fontsize=7.5, color=INK_COLOR)
    ax.legend(frameon=False, labelcolor=INK_COLOR, loc="upper left")
    ax.set_title("Asker · price vs living area (zoomed to the trend)", color=INK_SOFT_COLOR, fontsize=11, pad=10, loc="left")
    fig.tight_layout()
    fig.savefig(out_path, dpi=130, bbox_inches="tight")
    plt.close(fig)
    return n_above_view


def plot_price_by_type(sales: gpd.GeoDataFrame, out_path: Path) -> None:
    """Median price/m² per dwelling type, sorted ascending, with IQR whiskers."""
    recent = sales[sales["year"] >= BY_TYPE_MIN_YEAR].copy()
    recent["ppm2k"] = recent["ppm2"] / 1000
    low_cutoff, high_cutoff = recent["ppm2k"].quantile(0.01), recent["ppm2k"].quantile(0.97)
    recent = recent[recent["ppm2k"].between(low_cutoff, high_cutoff)]

    type_stats = []
    for dwelling_type in DWELLING_TYPE_DISPLAY_ORDER:
        ppm2k_values = recent.loc[recent["type_en"] == dwelling_type, "ppm2k"]
        if len(ppm2k_values) >= BY_TYPE_MIN_SAMPLE:
            type_stats.append((
                dwelling_type, ppm2k_values.median(), ppm2k_values.quantile(0.25), ppm2k_values.quantile(0.75)
            ))
    type_stats.sort(key=lambda stat: stat[1])
    y_positions = list(range(len(type_stats)))

    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    ax.hlines(y_positions, [stat[2] for stat in type_stats], [stat[3] for stat in type_stats],
              color="#8A5A36", lw=7, alpha=0.55)
    ax.plot([stat[1] for stat in type_stats], y_positions, "o", color="#F0D9A8", ms=9, zorder=3)
    for y, stat in zip(y_positions, type_stats):
        ax.text(stat[3] + 1.5, y, f"{stat[1]:.0f}k", va="center", color=INK_COLOR, fontsize=9)

    ax.set_yticks(y_positions)
    ax.set_yticklabels([stat[0] for stat in type_stats])
    ax.set_ylim(-0.5, len(type_stats) - 0.5)
    ax.set_xlim(0, max(stat[3] for stat in type_stats) * 1.2)
    ax.set_xlabel(f"Price per m²  (1000 NOK, sales {BY_TYPE_MIN_YEAR} onward)")
    ax.grid(True, axis="x", color=INK_COLOR, alpha=0.10, lw=0.6)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.set_title("Asker · median price/m² by dwelling type", color=INK_SOFT_COLOR, fontsize=11, pad=10, loc="left")
    fig.tight_layout()
    fig.savefig(out_path, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    sales = load_clean_sales(SRC)
    ppm2_low_cutoff, ppm2_high_cutoff = sales["ppm2"].quantile(0.02), sales["ppm2"].quantile(0.98)

    n_above_view = plot_price_vs_area(
        sales, ppm2_low_cutoff, ppm2_high_cutoff, ASSETS / "asker_price_vs_area.png"
    )
    plot_price_by_type(sales, ASSETS / "asker_price_by_type.png")

    for filename in ["asker_price_vs_area.png", "asker_price_by_type.png"]:
        print(filename, (ASSETS / filename).stat().st_size // 1024, "KB")
    print("rows:", len(sales), "| above-view:", n_above_view)


if __name__ == "__main__":
    main()
