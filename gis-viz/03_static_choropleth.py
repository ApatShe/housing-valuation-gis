"""Book Ch.16 — static choropleth: mapclassify quantile classification + contextily basemap.
Output: publication-style PNG."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import contextily as cx
from _data import load_sales, OUT


def main() -> None:
    sales = load_sales().to_crs(3857)  # web mercator for tile basemap
    fig, ax = plt.subplots(figsize=(10, 11))
    sales.plot(
        ax=ax, column="price_mnok", scheme="quantiles", k=7, cmap="plasma",
        markersize=10, alpha=0.85, legend=True,
        legend_kwds={"title": "Sale price (MNOK)", "loc": "lower right", "fontsize": 8},
    )
    cx.add_basemap(ax, source=cx.providers.CartoDB.Positron, attribution_size=5)
    ax.set_title("Asker — residential arms-length sale prices (Fritt salg)", fontsize=13)
    ax.set_axis_off()
    out_path = OUT / "03_static_price_map.png"
    fig.savefig(str(out_path), dpi=150, bbox_inches="tight")
    print(f"wrote {out_path} | {len(sales)} sales")


if __name__ == "__main__":
    main()
