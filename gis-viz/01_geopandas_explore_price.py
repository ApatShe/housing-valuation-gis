"""Book Ch.16 + Ch.20 — GeoPandas .explore(): interactive choropleth of sale price.
The #1 cross-repo technique (see ../notes/quishong-techniques.md). Output: interactive HTML."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _data import load_sales, OUT


def main() -> None:
    sales = load_sales().to_crs(4326)
    choropleth_map = sales.explore(
        column="price_mnok",
        scheme="quantiles", k=7, cmap="viridis", legend=True,
        tiles="CartoDB positron",
        marker_kwds={"radius": 4, "fillOpacity": 0.7},
        style_kwds={"stroke": False},
        tooltip=["bygningstype", "sale_year", "price_mnok", "bra_bolig"],
        name="Asker residential sales",
    )
    out_path = OUT / "01_explore_price.html"
    choropleth_map.save(str(out_path))
    print(f"wrote {out_path} | {len(sales)} sales")


if __name__ == "__main__":
    main()
