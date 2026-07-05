# Norwegian Housing Price Datasets — ArcGIS Online Survey

**Survey date:** 2026-06-30  
**Scope:** Public ArcGIS Online Feature Services with housing/property sale-price data for Norwegian cities.  
**Excluded from scope:** OsloMet `Boligpriser_Oslo_WFL1` (Oslo, already scraped) and Geodata/NTNU `Matrikkelbygg_Salg` (Asker, already scraped).

---

## Summary Ranking Table

| # | Dataset | Owner / Institution | City / Coverage | # Features | Key Price Fields | Public-Scrapable | Type | Vintage |
|---|---------|---------------------|-----------------|------------|-----------------|------------------|------|---------|
| **1** | `Boligpriser_Oslo_Trondheim_Bergen_WFL1` **Layer 1 (Bergen)** | `anderse_oslomet` / OsloMet | **Bergen** | 3,696 grid cells | `brg_AddSpatialJoin_Totalpris` (median NOK), `brg_AddSpatialJoin_Kvadratmeter` (median NOK/m²), `Antallsalg` | **Yes** (no token; note: license says no local storage w/o permission) | **Aggregate** (100 m grid, median per cell) | Published 2024-06-21 |
| **2** | `Boligpriser_Oslo_Trondheim_Bergen_WFL1` **Layer 2 (Trondheim)** | `anderse_oslomet` / OsloMet | **Trondheim** | 2,846 grid cells | `trhf_AddSpatialJoin_Totalpris` (median NOK), `trhf_AddSpatialJoin_Kvadratmete` (median NOK/m²), `trhf_AddSpatialJoin_BRA` (BRA m²), `Antaltransaksjoner` | **Yes** (same license caveat) | **Aggregate** (100 m grid, median per cell) | Published 2024-06-21 |
| **3** | `Matrikkelbygg_Salg` (reference — already scraped) | `christer.sandum@geodata.no_Geodata` / Geodata + NTNU | Asker municipality | 19,437 transactions | `eiendomkjopesum`, `sistefrittsalgeiendomkjopesum`, dates | Yes | **Per-transaction** | Published 2023-04-19 |
| **4** | `Støy_og_boligpriser_WFL1` (anderse_oslomet variant) | `anderse_oslomet` / OsloMet | Oslo + Bergen + Trondheim (noise+price overlay) | 5,969 Oslo / 3,696 Bergen / 2,846 Trondheim grid cells | Same fields as #1/#2 (identical data served through both this and the multi-city service) | Yes (same license caveat) | Aggregate | 2024-06-21 |
| **5** | `Støy_og_boligpriser_WFL1` (vegvesen variant) | `nilsst_kart_vegvesen` / Statens vegvesen | Oslo + Bergen + Trondheim | Same as above | Same fields | Yes | Aggregate | 2025-01-12 |
| **6** | `Total_Salgsverdi` | Geodata | **Asker** only (same coverage as Matrikkelbygg_Salg) | 5,401 polygons | `sum_sistefrittsalgeiendomkjopes` (aggregated sale price) | Yes | Aggregate (polygon areas, many nulls) | 2023-04-19 |
| 7 | `Boligomsetning_per_skolekrets_2015_2020` | `HedmarkenA1` | Hedmarken region (school districts) | ~unknown | Unknown (token required) | **No** — token required | Aggregate | 2015–2020 |
| 8 | NHH / UiB / BI / NTNU / HVL | — | Bergen / nationwide | — | — | **None found** | — | — |

---

## Detailed Dataset Profiles

### 1. OsloMet Multi-City: `Boligpriser_Oslo_Trondheim_Bergen_WFL1`

**ArcGIS Item ID:** `f40504dcb9544448bc3cd3a7efa58092`  
**Service URL:** `https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/Boligpriser_Oslo_Trondheim_Bergen_WFL1/FeatureServer`  
**Owner:** `anderse_oslomet` (OsloMet — Oslo Metropolitan University, urban studies / noise research group)  
**Published:** 2024-06-21  
**Access:** Public (no token required); license note: *"This layer should not be stored locally by third parties or re-used in other maps without permission by the data owners"* (applies to the Støy og boligpriser variant; the Bergen-Trondheim item has no licenseInfo field — but same caution applies)

**Layer structure:**

| Layer ID | Name | City | Features | CRS |
|----------|------|------|----------|-----|
| 0 | OsloBoligpriser 100m ruter | Oslo | 5,969 | EPSG:25833 |
| **1** | **Bergen 100m ruter** | **Bergen** | **3,696** | EPSG:25833 |
| **2** | **Trondheim 100m ruter** | **Trondheim** | **2,846** | EPSG:25833 |
| 3 | Veistøy (road noise zones) | Oslo+Bergen+Trondheim | 11,663 polygons | EPSG:25833 |

**Bergen layer (Layer 1) fields:**

| Field | Alias | Type | Notes |
|-------|-------|------|-------|
| `OBJECTID` | OID | Integer | row key |
| `brg_AddSpatialJoin_Totalpris` | **Median Totalpris** | Integer | Median transaction price (NOK) in the 100m cell |
| `brg_AddSpatialJoin_Kvadratmeter` | **Median Kvadratmeterpris** | Integer | Median NOK/m² in the 100m cell |
| `Antallsalg` | Antall transaksjoner | Integer | Transaction count aggregated into cell |

**Bergen aggregate statistics:**
- Total transactions underlying the grid: **11,581**
- Price range per cell: 1,100,000 – 30,000,000 NOK (median total)
- Average NOK/m²: **~34,873 kr/m²** across all cells
- Extent: xmin=-40,764 ymin=6,715,566 xmax=-14,664 ymax=6,748,966 (EPSG:25833 — covers Bergen municipality)

**Trondheim layer (Layer 2) fields:**

| Field | Alias | Type | Notes |
|-------|-------|------|-------|
| `OBJECTID` | OID | Integer | — |
| `trhf_AddSpatialJoin_BRA` | BRA m² | Integer | Median usable floor area |
| `trhf_AddSpatialJoin_Totalpris` | Median Totalpris | Integer | Median transaction price (NOK) |
| `trhf_AddSpatialJoin_Kvadratmete` | Median Kvadratmeterpris | Integer | Median NOK/m² |
| `Antaltransaksjoner` | Antall transaksjoner | Integer | Count |

**Trondheim aggregate statistics:**
- Total transactions: **10,171**
- Average price: **~4,289,000 NOK** per cell median

**Notes:**
- This is aggregated / gridded data, NOT per-transaction. Each point represents a 100m×100m grid cell with median values for all transactions within it.
- No date/year field — vintage unknown from fields alone, but item was created 2024-06-21, suggesting data is likely from ~2018–2023 Matrikkelen transactions.
- Bergen layer lacks BRA field (unlike Oslo and Trondheim layers).
- maxRecordCount = 2,000; with 3,696 Bergen cells you need 2 pages (offsets 0, 2000).
- Geometry is point (centroid of each 100m cell), EPSG:25833 (UTM zone 33N).
- The same data is also available through the `Støy_og_boligpriser_WFL1` service (layers 0–2) with identical schema. Both are public.

**How to scrape Bergen layer:**
```python
import urllib.request, urllib.parse, json

base = "https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/Boligpriser_Oslo_Trondheim_Bergen_WFL1/FeatureServer/1"
features = []
offset = 0
while True:
    params = urllib.parse.urlencode({
        "where": "1=1", "outFields": "*", "resultOffset": offset,
        "resultRecordCount": 2000, "f": "json"
    })
    with urllib.request.urlopen(f"{base}/query?{params}") as r:
        data = json.loads(r.read())
    batch = data.get("features", [])
    features.extend(batch)
    if len(batch) < 2000 or not data.get("exceededTransferLimit"):
        break
    offset += 2000
# 3,696 total features — 2 pages
```

---

### 2. OsloMet `Støy_og_boligpriser_WFL1` (duplicate data, two publishers)

Identical data to #1 served under a different service name. Two copies:
- `anderse_oslomet` version: `https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/St%C3%B8y_og_boligpriser_WFL1/FeatureServer` (created 2024-06-21)
- `nilsst_kart_vegvesen` / Statens vegvesen version: `https://services-eu1.arcgis.com/Omqj1DhF7kfdN8lE/arcgis/rest/services/St%C3%B8y_og_boligpriser_WFL1/FeatureServer` (created 2025-01-12 — likely an official copy made by road authority for noise study use)

The Statens vegvesen version (item `c6017e2e94cf49a2b686296a30838971`) has no license restriction noted. It is identical in layer structure.

---

### 3. Geodata `Total_Salgsverdi`

**Service URL:** `https://services.arcgis.com/2JyTvMWQSnM2Vi8q/arcgis/rest/services/Total_Salgsverdi/FeatureServer/0`  
**Coverage:** Asker municipality only (same bounding box as `Matrikkelbygg_Salg`)  
**Features:** 5,401 polygons  
**Fields:** `sum_sistefrittsalgeiendomkjopes` (summed sale price per polygon), `sum_bruttoarealtotalt` (summed gross area)  
**Note:** Many nulls in the sum_sistefrittsalgeiendomkjopes field. This is a summary view of the Matrikkelbygg_Salg transactions — not independently useful. Asker-only.

---

### 4. `Boligomsetning_per_skolekrets_2015_2020` (HedmarkenA1)

**Item ID:** `b9dc286cf3504941a81482b31b2c60f5`  
**Coverage:** Hedmarken region (Innlandet, school-district polygons), 2015–2020  
**Access:** **Token required** — not public-scrapable without an account.  

---

### 5. Institutions Searched — No Results

Comprehensive search for the following institutions found **zero relevant public Feature Services** on ArcGIS Online:

| Institution | Patterns searched | Result |
|-------------|-------------------|--------|
| NHH — Norges Handelshøyskole | `_nhh`, "NHH bolig", "NHH eiendom", "NHH Bergen housing" | Nothing |
| UiB — University of Bergen | `_uib`, "UiB eiendom", "Bergen kommune eiendom" | Nothing |
| Handelshøyskolen BI | `_bi` | Nothing relevant |
| HVL | `_hvl` | Nothing |
| NMBU | `_nmbu` | Nothing |
| Bergen kommune | "Bergen kommune eiendom" | Parking zone only (not price data) |
| Vestland fylke | "Vestland fylke bolig", "Vestland bolig" | Nothing |
| SSB (via ArcGIS) | "Statistisk sentralbyrå bolig" | WMS raster services only (boliger på rutenett) — no price data |

**Note:** Owner-wildcard queries (`owner:*_nhh`, `owner:*_uib`) return ArcGIS's global default results (10,000 hits from Esri live feeds) rather than doing true suffix matching — this search method is not reliable for org discovery via ArcGIS REST API.

---

## Search Terms Yielding Zero Results

The following searches returned 0 results on ArcGIS Online (indicating these datasets are not publicly published there):
- Eiendomspriser Bergen
- Kvadratmeterpris Bergen
- Boligomsetning Bergen
- Salgspris bolig Bergen
- boligsalg Bergen
- Matrikkelbygg Bergen
- eiendomssalg Bergen
- bolig Bergen pris
- eiendom Bergen pris
- boligpris Stavanger
- NHH bolig / NHH eiendom
- UiB eiendom
- boligtransaksjon
- eiendomstransaksjon
- salgspris eiendom
- Hordaland bolig / eiendom
- Vestland fylke bolig
- Boligdata Bergen
- housing transaction Bergen Norway
- boligomsetning kommuner
- boligsalg transaksjoner
- Norway property transactions
- NHH Bergen housing

---

## Verdict

### Is there a usable Bergen housing-price dataset?

**Yes — one dataset:** OsloMet's `Boligpriser_Oslo_Trondheim_Bergen_WFL1` **Layer 1** covers Bergen with 3,696 100m-grid cells (representing 11,581 underlying transactions), carrying median Totalpris and median Kvadratmeterpris per cell. It is publicly accessible without a token.

**Caveats:**
1. **Aggregate, not per-transaction.** Each point is a 100m×100m grid cell with median values — you get spatial price surfaces but cannot reconstruct individual sales.
2. **No date field / single vintage.** The layer appears to be a one-time snapshot (published June 2024, likely covering transactions from ~2018–2023). You cannot do time-series analysis within this dataset.
3. **No BRA field for Bergen** (unlike Oslo and Trondheim layers). You have total price and NOK/m², but not the floor area separately.
4. **License caveat.** The related `Støy_og_boligpriser_WFL1` item explicitly says "should not be stored locally by third parties or re-used without permission." The Bergen-Trondheim item has no licenseInfo but is the same dataset.

### Best dataset to scrape next

**Primary recommendation: `Boligpriser_Oslo_Trondheim_Bergen_WFL1` Layer 1 (Bergen)**  
- 3,696 features, 2 pages at maxRecordCount=2000
- Gives a full spatial coverage of Bergen's housing price surface
- Same format/schema as the Oslo layer already processed
- EPSG:25833, point geometry (100m grid centroids)

**Secondary: Layer 2 (Trondheim)** — 2,846 features, same structure, adds a third city.  
Both can be scraped in the same script by iterating over layer IDs 1 and 2.

### What's missing / alternative sources to investigate

- **Per-transaction Bergen data** does not appear to be on ArcGIS Online from any Norwegian institution. The underlying data (Matrikkelen property transactions) is controlled by Kartverket and not publicly exposed at transaction level via ArcGIS.
- **Eiendom Norge** publishes aggregate statistics but not as ArcGIS feature services.
- **Ambita / Infoland / Tinglysing.no** have per-transaction price data but require commercial access.
- **SSB's Boliger på rutenett** (WMS from Geonorge) provides building counts on a grid but not prices.

---

## Raw Service Endpoints (for scraping)

```
Bergen (Layer 1):
https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/Boligpriser_Oslo_Trondheim_Bergen_WFL1/FeatureServer/1/query

Trondheim (Layer 2):
https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/Boligpriser_Oslo_Trondheim_Bergen_WFL1/FeatureServer/2/query

Oslo (Layer 0 — already known):
https://services7.arcgis.com/cGEIl7tKBoA2tWVq/arcgis/rest/services/Boligpriser_Oslo_Trondheim_Bergen_WFL1/FeatureServer/0/query

Vegvesen mirror (Bergen = Layer 1, same data, less restrictive license):
https://services-eu1.arcgis.com/Omqj1DhF7kfdN8lE/arcgis/rest/services/St%C3%B8y_og_boligpriser_WFL1/FeatureServer/1/query
```

Query parameters: `where=1=1&outFields=*&resultOffset=<offset>&resultRecordCount=2000&f=json`
