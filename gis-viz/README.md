# gis-viz — Quishong-book GIS visualizations on the Asker Matrikkel data

Standalone visualization workspace (separate `.venv` from openavmkit, using the book's toolset).
Each script renders the scraped Asker sales (`../data/matrikkelbygg_salg.parquet`) with a technique
from *Introduction to GIS Programming* (Qiusheng Wu, 2025). Cleaning is shared in `_data.py`
(arms-length "Fritt salg" residential sales, one row per property/sale, price 1–99 pct).

| Script | Book technique (chapter) | Output |
|---|---|---|
| `01_geopandas_explore_price.py` | **GeoPandas `.explore()`** interactive choropleth (Ch.16/20) | `outputs/01_explore_price.html` |
| `02_leafmap_map.py` | **Leafmap** basemap + price heatmap + points (Ch.20) | `outputs/02_leafmap_heatmap.html` |
| `03_static_choropleth.py` | **mapclassify** quantiles + **contextily** basemap (Ch.16) | `outputs/03_static_price_map.png` |
| `04_folium_cluster.py` | **Folium** MarkerCluster of individual sales (Ch.20) | `outputs/04_folium_cluster.html` |

## Run
```bash
PY=/home/apatshe/personal/housing/gis-viz/.venv/bin/python
$PY /home/apatshe/personal/housing/gis-viz/01_geopandas_explore_price.py   # etc.
```
Open the `.html` files in a browser; the `.png` is a static map. Re-create the env with:
`uv venv .venv --python 3.12 && uv pip install geopandas pyarrow folium mapclassify contextily leafmap matplotlib rioxarray`

Data provenance & schema: see `../notes/geomap-matrikkel-schema.md` and `../notes/scrape_arcgis_layer.py`.
