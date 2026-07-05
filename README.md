# Housing Valuation & GIS Analytics

An end-to-end mass-appraisal (AVM) study on real Norwegian residential sales: discovering and
scraping public ArcGIS feature services, spatial feature engineering, an
[openavmkit](https://github.com/larsiusprime/openavmkit)-based automated valuation model
(MRA + gradient boosting), and an IAAO-standard ratio study — honestly evaluated, including
where it falls short.

Self-directed, outside coursework. The live results (interactive dashboard, comparable-sales
explorer, GIS choropleth) are published on
[apatshe.github.io](https://apatshe.github.io/#analytics); this repo holds the pipeline behind them.

## Pipeline

```
scrape (ArcGIS REST / WFS)  →  prep (clean + join real lot area)  →  openavmkit
      │                                                              (assemble → clean → model)
      ▼                                                                     │
 data/*.parquet                                                            ▼
 (not redistributed,                                          MRA + LightGBM + median ensemble
  see below)                                                   → IAAO ratio-study report
                                                                          │
                                                                          ▼
                                                     dashboard_export/*  →  apatshe.github.io/data/*.json
                                                     gis-viz/*           →  standalone map exports
```

| Directory | What it does |
|---|---|
| [`scraping/`](scraping/) | `scrape_arcgis_layer.py` — paginates any public ArcGIS `FeatureServer` layer (no token) into a GeoParquet/CSV. Used against Geodata/NTNU's `Matrikkelbygg_Salg` (Asker) service. |
| [`pipeline/`](pipeline/) | The [openavmkit](https://github.com/larsiusprime/openavmkit) locality adapter: `fetch_teig.py` (real cadastral lot area from Geonorge's Teig WFS), `prep_asker.py` (cleans the raw scrape into openavmkit's schema), `settings.json` (locality config), `run_pipeline.py` (headless assemble → clean → model runner, no Jupyter). |
| [`dashboard_export/`](dashboard_export/) | Turns the model output into the small JSON files the live site's dashboard, comps table, GIS grid, and figures render from. |
| [`gis-viz/`](gis-viz/) | Standalone GeoPandas / Leafmap / Folium / contextily visualizations of the sales data (interactive choropleth, heatmap, marker clusters, static map). |
| [`docs/`](docs/) | Write-ups: the full build log and every settings/schema fix required, a schema reference for the scraped layer, a survey of every public Norwegian housing-price dataset found, and methodology notes. |

## Results

Residential model, holdout test set, MRA + LightGBM + median ensemble, evaluated against
[IAAO](https://www.iaao.org/) ratio-study standards (target: median ratio 0.90–1.10, COD ≤ 15):

| Metric (holdout, time-adjusted) | MRA | LightGBM | Ensemble |
|---|---|---|---|
| Median ratio | 1.12 | 1.12 | **1.09** |
| COD (untrimmed / trimmed 5%) | 80.0 / 54.7 | 81.0 / 51.9 | 82.1 / 53.2 |
| PRD | 1.57 | 1.56 | 1.56 |

**Read honestly:** the model is *well-calibrated* — the ensemble's median ratio (1.09) sits
right inside the IAAO band — but its **COD is roughly 3–5x the IAAO ceiling**, i.e. it's
accurate on average but not uniform across properties. That's expected for a first
end-to-end build on a thin public feature set (no year-built/condition/quality at first pass,
a footprint standing in for lot size). Five follow-up passes closed part of that gap —
deriving building age (now the #2 LightGBM feature), OSM proximity features
(parks/water/transit), a 3x wider sales window, a corrected vacant/improved split, and
swapping the footprint proxy for **real cadastral lot area** pulled from Geonorge's Teig WFS
(99.6% coverage) — each verified with a controlled before/after, not just re-run and eyeballed.
Net effect: calibration held (median ratio ~1.09 → ~1.04–1.06 depending on frame) and trimmed
COD improved modestly (53 → ~46–50). COD is still well above target; the write-up in
[`docs/asker-build-summary.md`](docs/asker-build-summary.md) is explicit about what moved,
what didn't, and why the remaining gap is a **feature-thinness problem** (no quality/condition
data exists in any open Norwegian source), not a tuning problem — including one caught
measurement artifact (the raw ratio-study report divides by *nominal* not *time-adjusted*
price, which alone swings the headline ratio from 1.09 to 2.96 on the same model).

## Data & licensing

**No property data is committed to this repository.** The underlying data is a public but
NTNU/Geodata-served ArcGIS feature layer of Asker municipality building + transaction records
(`Matrikkelbygg_Salg`) — reachable anonymously with no token, but its bulk-redistribution
terms are unconfirmed (see [`docs/geomap-matrikkel-schema.md`](docs/geomap-matrikkel-schema.md)).
Cadastral lot geometry comes from Geonorge's open "Matrikkelen – Eiendomskart Teig" WFS
(CC BY 4.0). OSM distance features come from OpenStreetMap (ODbL).

To reproduce, point `scraping/scrape_arcgis_layer.py` at the service URL in
`docs/geomap-matrikkel-schema.md`, then run the `pipeline/` scripts in order. See
[`docs/no-housing-price-datasets-survey.md`](docs/no-housing-price-datasets-survey.md) for
every other public Norwegian housing dataset surveyed while scoping this (most are
2016-vintage 100 m aggregate grids — Asker's per-transaction feed is the only one found that's
actually fit for AVM modeling).

## Reproducing

```bash
# 1. scrape the source layer (no token needed)
uv run --with requests --with geopandas --with pyarrow \
  python scraping/scrape_arcgis_layer.py --url <FeatureServer layer URL> \
  --out data/matrikkelbygg_salg.parquet --csv data/matrikkelbygg_salg.csv

# 2. real cadastral lot area (resumable, paginated WFS fetch)
python pipeline/fetch_teig.py

# 3. clean + join into openavmkit's schema
python pipeline/prep_asker.py

# 4. run the openavmkit pipeline (assemble -> clean -> model), needs openavmkit installed
python pipeline/run_pipeline.py
```

`dashboard_export/*.py` and `gis-viz/*.py` each read the resulting parquet/model output
directly (see each script's docstring for exact inputs/outputs) and have no further ordering
dependency between them.

## Stack

Python · GeoPandas · [openavmkit](https://github.com/larsiusprime/openavmkit) (MRA, LightGBM,
IAAO ratio study) · Leafmap · Folium · contextily · Leaflet (site-side) · ArcGIS REST API ·
WFS (Geonorge) · OpenStreetMap

## Related

- Live dashboard: [apatshe.github.io/#analytics](https://apatshe.github.io/#analytics)
- Upstream AVM toolkit fork: [openavmkitPatrick](https://github.com/ApatShe/openavmkitPatrick)
