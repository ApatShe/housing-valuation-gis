"""Book Ch.20 — Folium MarkerCluster: individual sales as clustered, popup-able markers.
Output: interactive HTML."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import folium
from folium.plugins import MarkerCluster
from _data import load_sales, OUT


def main() -> None:
    sales = load_sales().to_crs(4326)
    cluster_map = folium.Map(location=[59.83, 10.43], zoom_start=11, tiles="CartoDB positron")
    marker_cluster = MarkerCluster(name="Asker sales").add_to(cluster_map)
    for _, sale in sales.iterrows():
        area_html = f"<br>{sale['bra_bolig']:.0f} m²" if sale["bra_bolig"] > 0 else ""
        folium.CircleMarker(
            location=[sale.geometry.y, sale.geometry.x], radius=4, fill=True, fill_opacity=0.7,
            popup=folium.Popup(f"<b>{sale['bygningstype']}</b><br>{int(sale['sale_year'])}: "
                               f"{sale['price_mnok']:.2f} MNOK{area_html}", max_width=250),
        ).add_to(marker_cluster)
    folium.LayerControl().add_to(cluster_map)
    out_path = OUT / "04_folium_cluster.html"
    cluster_map.save(str(out_path))
    print(f"wrote {out_path} | {len(sales)} sales")


if __name__ == "__main__":
    main()
