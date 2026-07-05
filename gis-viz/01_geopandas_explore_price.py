"""Book Ch.16 + Ch.20 — GeoPandas .explore(): interactive choropleth of sale price.
The #1 cross-repo technique (see ../notes/quishong-techniques.md). Output: interactive HTML."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _data import load_sales, OUT

g = load_sales().to_crs(4326)
m = g.explore(
    column="price_mnok",
    scheme="quantiles", k=7, cmap="viridis", legend=True,
    tiles="CartoDB positron",
    marker_kwds={"radius": 4, "fillOpacity": 0.7},
    style_kwds={"stroke": False},
    tooltip=["bygningstype", "sale_year", "price_mnok", "bra_bolig"],
    name="Asker residential sales",
)
out = OUT / "01_explore_price.html"
m.save(str(out))
print(f"wrote {out} | {len(g)} sales")
