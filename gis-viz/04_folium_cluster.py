"""Book Ch.20 — Folium MarkerCluster: individual sales as clustered, popup-able markers.
Output: interactive HTML."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import folium
from folium.plugins import MarkerCluster
from _data import load_sales, OUT

g = load_sales().to_crs(4326)
m = folium.Map(location=[59.83, 10.43], zoom_start=11, tiles="CartoDB positron")
mc = MarkerCluster(name="Asker sales").add_to(m)
for _, r in g.iterrows():
    area = f"<br>{r['bra_bolig']:.0f} m²" if r["bra_bolig"] > 0 else ""
    folium.CircleMarker(
        location=[r.geometry.y, r.geometry.x], radius=4, fill=True, fill_opacity=0.7,
        popup=folium.Popup(f"<b>{r['bygningstype']}</b><br>{int(r['sale_year'])}: "
                           f"{r['price_mnok']:.2f} MNOK{area}", max_width=250),
    ).add_to(mc)
folium.LayerControl().add_to(m)
out = OUT / "04_folium_cluster.html"
m.save(str(out))
print(f"wrote {out} | {len(g)} sales")
