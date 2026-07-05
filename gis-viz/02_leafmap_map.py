"""Book Ch.20 — Leafmap (folium backend): basemap + sales-price heatmap + sampled points.
Leafmap is the book's flagship interactive-mapping library. Output: interactive HTML."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leafmap.foliumap as leafmap
from _data import load_sales, OUT

g = load_sales().to_crs(4326)
g["lat"] = g.geometry.y
g["lon"] = g.geometry.x

m = leafmap.Map(center=[59.83, 10.43], zoom=11)
m.add_basemap("CartoDB.Positron")
m.add_heatmap(
    data=g[["lat", "lon", "price"]], latitude="lat", longitude="lon", value="price",
    name="Price heatmap", radius=18,
)
sample = g.sample(min(len(g), 3000), random_state=1)
m.add_points_from_xy(
    sample, x="lon", y="lat",
    popup=["bygningstype", "sale_year", "price_mnok", "bra_bolig"],
    layer_name="Sales points",
)
out = OUT / "02_leafmap_heatmap.html"
m.to_html(str(out))
print(f"wrote {out} | {len(g)} sales")
