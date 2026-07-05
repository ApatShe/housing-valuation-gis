"""Book Ch.20 — Leafmap (folium backend): basemap + sales-price heatmap + sampled points.
Leafmap is the book's flagship interactive-mapping library. Output: interactive HTML."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leafmap.foliumap as leafmap
from _data import load_sales, OUT

MAP_SAMPLE_SIZE = 3000


def main() -> None:
    sales = load_sales().to_crs(4326)
    sales["lat"] = sales.geometry.y
    sales["lon"] = sales.geometry.x

    leaflet_map = leafmap.Map(center=[59.83, 10.43], zoom=11)
    leaflet_map.add_basemap("CartoDB.Positron")
    leaflet_map.add_heatmap(
        data=sales[["lat", "lon", "price"]], latitude="lat", longitude="lon", value="price",
        name="Price heatmap", radius=18,
    )
    sample = sales.sample(min(len(sales), MAP_SAMPLE_SIZE), random_state=1)
    leaflet_map.add_points_from_xy(
        sample, x="lon", y="lat",
        popup=["bygningstype", "sale_year", "price_mnok", "bra_bolig"],
        layer_name="Sales points",
    )
    out_path = OUT / "02_leafmap_heatmap.html"
    leaflet_map.to_html(str(out_path))
    print(f"wrote {out_path} | {len(sales)} sales")


if __name__ == "__main__":
    main()
