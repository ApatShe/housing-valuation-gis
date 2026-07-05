# Oslo Boligpriser ArcGIS Dataset — Investigation Report

**Date:** 2026-06-30  
**Service owner:** anderse_oslomet (OsloMet university)  
**Primary URL:** `https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/Boligpriser_Oslo_WFL1/FeatureServer`

---

## 1. API Scrapability

The service is fully public and anonymous — no token required.

| Property | Value |
|---|---|
| maxRecordCount | 2000 |
| supportsPagination | true |
| capabilities | Query |
| geometry type | esriGeometryPoint (WGS84 / EPSG:4326) |
| authentication | none (anonymous) |

**Verdict: fully scrapable with standard pagination.** The existing scraper at `notes/scrape_arcgis_layer.py` works without modification. A full 34,404-row scrape of layer 0 completed successfully in under 5 minutes.

### Boligpriser_WFL1 layer index (Task 4)

The service name `Boligpriser_WFL1` does not resolve as a standalone FeatureServer — the org's public service catalogue only lists two named services:

- `Boligpriser_Oslo_WFL1` (the one being scraped)
- `Boligpriser_Oslo_Trondheim_Bergen_WFL1` (5,969 points)

All attempts to hit `Boligpriser_WFL1/FeatureServer` or any of its layer indices (0–4) return HTTP 400 "Invalid URL". It appears to be an alias or internal reference that does not resolve publicly.

---

## 2. Field Semantics & Granularity

### Layer 0 — "Kvadratmeterpris 100 m leiligheter" (the scraped layer)

This layer is **not a per-transaction dataset**. It is a 100 m spatial grid (fishnet) over Oslo where each cell has been joined to underlying transaction data via ArcGIS Spatial Join.

Key evidence:
- Total rows: 34,404 (grid cells)
- Rows with `Join_Count = 0`: 31,461 (91.5%) — cells with no transactions; BRA/Totalpris/Kvadratmeterpris are null
- Rows with `Join_Count = 1`: 944 — cells with exactly one transaction matched
- Rows with `Join_Count > 1`: 1,999 (67.9% of data-bearing rows) — cells where multiple transactions were averaged/aggregated

**Join_Count distribution (data-bearing rows only, n=2,943):**
- min=1, max=34, mean=3.60, median=2
- Only 944 rows (32%) represent single-transaction observations

**Arithmetic consistency check:**  
`Totalpris / BRA ≈ Kvadratmeterpris` with mean 1.3% deviation (max 29.9%). This confirms Kvadratmeterpris is derived as Totalpris/BRA — it is the price-per-sqm *of the aggregated cell*, not an independently recorded figure.

**Implication for AVM:** When Join_Count > 1, Totalpris is a *sum* of multiple transactions, BRA is presumably summed or averaged, and Kvadratmeterpris is a cell-level average. Individual transactions cannot be recovered from layer 0.

### Layers 1–3 — Per-transaction data (much richer)

These layers were not in the original task scope but are also publicly accessible on the same FeatureServer:

| Layer | Name | Count | Fields |
|---|---|---|---|
| 1 | Rekkehuspriser | 514 | id, Boligtype, Eierform, BRA, Totalpris, Kvadratmeterpris, Lat, Lon, Building_Nr, Building_type, Lden, noise/traffic vars |
| 2 | Eneboligpriser | 538 | same |
| 3 | Leilighetspriser | 10,596 | same |

**Layer 3 sample stats (n=2,000):**
- Totalpris median: 3,587,314 NOK
- Kvadratmeterpris median: 66,034 NOK/sqm
- BRA median: 65 sqm
- Boligtype: Leilighet (100% of this layer, as expected)
- Eierform: Borettslag 57.5%, Selveier 42.5%
- Building_type codes: 143 (largest block of flats), 142 (medium block), 111 (detached house), 136 (terraced house) — same codelist as Matrikkel

These are individual transaction-level records. Each row has a `Building_Nr` (Norwegian Bygningsnummer / Matrikkel building identifier), `Building_type` (the standard Norwegian kode), and `Eierform` (ownership form). **Layers 1–3 are far more useful for AVM purposes than layer 0.**

---

## 3. Coverage & Vintage

**Geographic extent (layer 0, EPSG:25833 native):**
- xmin: 255,084 — xmax: 273,284
- ymin: 6,638,665 — ymax: 6,657,365
- Corresponds to WGS84 lon 10.61–10.96, lat 59.81–59.99 — central Oslo municipality, not greater Oslo region.

**Temporal coverage:**
- ArcGIS item created: 2024-06-17
- ArcGIS item last modified: 2024-12-16
- Item snippet (Norwegian): "Kartet viser sammenhengen mellom boligpriser og vegtrafikkstøy i Oslo" (The map shows the relationship between housing prices and road traffic noise in Oslo)
- The "Boligpriser Oslo September 2016" reference in related items suggests the **underlying transaction data is from approximately 2016**, though the web map itself was published in 2024. This is consistent with the noise study framing — traffic noise research datasets are often based on a historical snapshot.
- No date fields exist in any of the layers (no `sale_date` or equivalent)
- Layer 4 (`Vegstoy_Oslo`) noise polygons have null `measureTime_beginPosition`/`endPosition`, so exact vintage cannot be confirmed from the data itself

**License:** "This layer should not be stored locally by third parties or re-used in other maps without permission by the data owners." — OsloMet explicitly restricts redistribution.

---

## 4. Scraped Data Stats (Layer 0)

Scraper command used:
```
/home/apatshe/personal/housing/openavmkitPatrick/.venv/bin/python \
  /home/apatshe/personal/housing/notes/scrape_arcgis_layer.py \
  --url "https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/Boligpriser_Oslo_WFL1/FeatureServer/0" \
  --out /home/apatshe/personal/housing/data/boligpriser_oslo.parquet \
  --csv /home/apatshe/personal/housing/data/boligpriser_oslo.csv
```

Output files:
- `/home/apatshe/personal/housing/data/boligpriser_oslo.parquet`
- `/home/apatshe/personal/housing/data/boligpriser_oslo.csv`

**Full dataset stats:**

| Metric | Value |
|---|---|
| Total rows | 34,404 |
| Columns | 8 (geometry, OBJECTID, Join_Count, TARGET_FID, BRA, Totalpris, Kvadratmeterpris, ORIG_FID) |
| Rows with data (JC>0) | 2,943 (8.6%) |
| Totalpris median (data rows) | 10,399,000 NOK |
| Kvadratmeterpris median (data rows) | 66,124 NOK/sqm |
| BRA median (data rows) | 173 sqm |
| Join_Count median (data rows) | 2 |
| Geometry | Point, EPSG:4326, WGS84 |

Note: the aggregated Totalpris/BRA/Kvadratmeterpris are inflated vs. per-unit values because JC>1 rows sum multiple transactions.

---

## 5. Sibling Datasets

### Boligpriser_Oslo_Trondheim_Bergen_WFL1

- 5,969 point features
- Fields: `oslo_AddSpatialJoin_BRA`, `oslo_AddSpatialJoin_Totalpris`, `oslo_AddSpatialJoin_Kvadratmete`, `Antall_transaksjoner`
- `Antall_transaksjoner` = equivalent of `Join_Count` — same spatial-aggregate structure
- Coverage: Oslo + Trondheim + Bergen (three cities)
- Same limitations as the Oslo-only layer: spatially aggregated, no per-transaction records, no sale dates

### Boligpriser_WFL1 (attempted)

Not accessible. Returns 400 "Invalid URL" for all layer indices on both FeatureServer and MapServer. Not listed in the org's public service catalogue. Likely a private/internal service or a decommissioned endpoint.

---

## 6. OpenAVMKit Fit Assessment

### What Asker (no-asker) requires

From `/home/apatshe/personal/housing/openavmkitPatrick/notebooks/pipeline/data/no-asker/in/settings.json`:

Required fields per record:
- `key` — unique property/parcel identifier
- `key_sale` — unique sale identifier
- `sale_price` (Float64)
- `sale_date` (datetime, `%Y-%m-%d`)
- `valid_sale` — flag for arm's-length sales
- `vacant_sale` — flag for vacant land sales
- `bldg_area_finished_sqm` (Float64)
- `land_area_sqm` (Float64)
- `bldg_stories` (Float64)
- `bldg_units` (Float64)
- `bldg_type` (categorical string)
- `bldg_type_kode` (Int64) — Matrikkel building type codes (e.g. 111, 112, 121, 122, 131…)
- `bldg_year_built` (Float64)

The model filter uses `bldg_type_kode` values `[111, 112, 121, 122, 131, 133, 136, 141, 142, 143, 144, 145, 146]` for the residential group. Time adjustment uses quarterly periods. The pipeline requires multiple years of dated sales (configured as `use_sales_from: 2018`).

### What Oslo Boligpriser provides

**Layer 0 (scraped):**
- No sale_date (critical missing field)
- No key / key_sale identifiers
- No valid_sale / vacant_sale flags
- No land_area_sqm, bldg_stories, bldg_units, bldg_year_built
- BRA present, but aggregated at grid-cell level
- Totalpris present, but aggregated (sum of N transactions per cell when JC>1)
- Geometry (point, grid centroid — not property location)

**Layers 1–3 (per-transaction, not scraped):**
- No sale_date (still missing)
- Has `Building_Nr` (Matrikkel building ID — usable as a partial key)
- Has `Building_type` (numeric Matrikkel codes — maps directly to `bldg_type_kode`)
- Has `Boligtype` (Leilighet/Rekkehus/Enebolig — maps to `bldg_type`)
- Has `Eierform` (Selveier/Borettslag — ownership form, useful for filtering)
- Has `BRA` (per transaction — usable as `bldg_area_finished_sqm`)
- Has `Totalpris` (per transaction — usable as `sale_price`)
- No land_area_sqm, bldg_stories, bldg_units, bldg_year_built

### Gap analysis

| OpenAVMKit field | Oslo layer 0 | Oslo layers 1–3 | Bridgeable? |
|---|---|---|---|
| sale_date | absent | absent | No — fatal gap |
| sale_price | aggregate only | per-transaction | Layers 1–3: yes |
| bldg_area_finished_sqm | aggregate only | per-transaction | Layers 1–3: yes |
| key / key_sale | absent | Building_Nr (partial) | Partial |
| bldg_type_kode | absent | Building_type (Matrikkel codes) | Yes |
| bldg_type | absent | Boligtype | Yes |
| valid_sale | absent | absent | No — assume all valid? |
| land_area_sqm | absent | absent | No |
| bldg_stories | absent | absent | No |
| bldg_units | absent | absent | No |
| bldg_year_built | absent | absent | No |
| Geometry | grid centroid | property point | Layers 1–3: yes |

### Can a `no-oslo` locality be built?

**Short answer: No, not from this dataset alone.**

The single most critical missing field is `sale_date`. OpenAVMKit's pipeline performs:
- Time-adjustment (quarterly normalization)
- Train/test split by year (`use_sales_from`, `test_sales_from`)
- Temporal filtering for ratio studies (`look_back_years`)

None of this is possible without a sale date. Even if we used only layers 1–3 (which have per-transaction data), there is no date information, and the data appears to be a single cross-sectional snapshot from approximately 2016. A one-vintage snapshot cannot support temporal modeling.

**Secondary gaps:** Missing `land_area_sqm`, `bldg_stories`, `bldg_units`, and `bldg_year_built` would degrade model quality. These can be partially compensated by spatial lag and geometry features, but some are expected by the Asker model's `ind_vars` list.

**What is possible:**
1. Using layers 1–3 combined (~11,648 individual transactions), one could build a static hedonic regression or a single-period LightGBM model using BRA + Building_type + Eierform + geometry. This would not meet OpenAVMKit's full pipeline requirements but could serve as a simple price-surface map.
2. The `Building_Nr` field enables cross-referencing against other Matrikkel-derived datasets to backfill `land_area_sqm`, `bldg_year_built`, etc. — but sale_date still cannot be recovered from Matrikkel without access to grunnboken (land registry) or Eiendomsverdi/Ambita transaction feeds.
3. The dataset could be used as a supplementary spatial validation layer (e.g., comparison against a fully-dated model's predictions).

---

## 7. Recommendation

**Do not use Boligpriser_Oslo_WFL1 as primary input for a `no-oslo` OpenAVMKit locality.**

Blocking reasons:
1. **No sale dates** — the pipeline cannot function without temporal information
2. **Single vintage (~2016)** — too old to use as a valuation basis in 2025/2026
3. **License restriction** — OsloMet explicitly prohibits local storage by third parties without permission (a copy already exists in `data/boligpriser_oslo.parquet` from this investigation, but should not be used in production)
4. **Layer 0 is spatially aggregated** — unsuitable for per-property AVM

**Alternative paths to a `no-oslo` locality:**
- **Eiendomsverdi / Ambita API** — provides dated, per-transaction sales with full Matrikkel linkage (commercial, requires subscription)
- **Statistisk sentralbyrå (SSB)** — publishes aggregated housing price statistics but not individual transactions
- **FINN.no / Eiendomsverdi public data** — individual listings with some transaction data, but still lacks Matrikkel linkage and clean AVM-ready fields
- **Grunnboken (Kartverket)** — the authoritative source for ownership and transaction history; accessible via Kartverket's APIs with appropriate permissions

If a `no-oslo` locality is desired, the recommended approach is to acquire a proper transaction dataset with sale dates from Eiendomsverdi or a similar source, then configure OpenAVMKit following the same pattern as `no-asker`.
