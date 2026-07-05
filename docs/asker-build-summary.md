# OpenAVMKit Build Summary — Asker, Norway (`no-asker`)

Built and ran an OpenAVMKit locality for Asker end-to-end, fully headless (no Jupyter).
All three pipeline stages (assemble → clean → model) complete cleanly with `exit 0`,
producing MRA + LightGBM + ensemble valuations and an IAAO ratio-study report.

- Repo: `/home/apatshe/personal/housing/openavmkitPatrick`
- Venv: `/home/apatshe/personal/housing/openavmkitPatrick/.venv/bin/python`
- Locality dir: `notebooks/pipeline/data/no-asker/`

## What was built

| File | Purpose |
|---|---|
| `notebooks/pipeline/data/no-asker/fetch_teig.py` | Paginates Geonorge Teig WFS, computes real cadastral lot area per matrikkelnummer → `teig_lot_area.parquet` |
| `notebooks/pipeline/data/no-asker/teig_lot_area.parquet` | Real lot area (m², EPSG:25833) per (gardsnr, bruksnr, festenr); 51,773 rows |
| `notebooks/pipeline/data/no-asker/prep_asker.py` | Loads raw Matrikkelen parquet, joins real lot area, precomputes all canonical fields, writes clean GeoParquet |
| `notebooks/pipeline/data/no-asker/in/asker.parquet` | Clean input (19,437 rows, EPSG:4326 points); `land_area_sqm` = real lot area (99.6%) |
| `notebooks/pipeline/data/no-asker/in/settings.json` | OpenAVMKit settings (no `calc` block; 1:1 column mapping) |
| `notebooks/pipeline/data/no-asker/run_pipeline.py` | Headless runner reproducing notebooks 01/02/03 |

Prep output: 19,437 rows; **8,834 valid_sale=True** (4,246 vacant_sale=True);
17,914 with a sale date; 13,658 with price > 10,000.

## Stage outcomes

| Stage | Result | Key counts |
|---|---|---|
| 1 — assemble | OK | 15,726 universe parcels; 8,834 valid sales; residential model group: 6,808 parcels / 6,759 sales (4,511 improved, 2,248 vacant) |
| 2 — clean | OK | fill → horizontal-equity clusters → time adjustment (quarterly) → sales scrutiny dropped 354 outliers (3,424 → 3,070 valid) |
| 3 — model | OK | canonical split: 2,549 sales (train 2,039 / test 510); MRA, LightGBM (50-trial tuning), and median ensemble all ran; ratio-study report written |

## Settings / data fixes that were required

The draft settings and onboarding spec were directionally right but several concrete
details did not match the actual code in this repo. Fixes applied (each one was a real
blocker, fixed by reading the source):

1. **Point geometry dropped by the loader.** `load_dataframe` calls
   `clean_geometry(..., ensure_polygon=True)`, which discards all non-polygon rows — it
   dropped 100% of our Point geometries and emptied the universe. Fix: set
   `"geometry": false` on the `geo_parcels` load entry. `gpd.read_parquet` still returns a
   GeoDataFrame with valid Points, so lat/lon and GIS-area enrichment still work, and
   polygon enforcement is skipped.
2. **Universe-vs-sales de-dup.** byggid (the `key`) repeats (same building, multiple
   sales). The universe merge requires de-dup on `key`; the sales merge must keep all rows.
   Fix: merge entries are now dicts —
   `universe: [{id, dupes:{subset:[key],...,drop:true}}]`,
   `sales: [{id, dupes:{allow:true}}]`.
3. **`key_sale` was not unique.** A single byggid can have multiple *distinct* transactions
   on the same date (different price/matrikkelenhet). `key + "_" + sale_date` collided
   (7,969 unique out of 8,834), which crashed time adjustment ("cannot reindex on an axis
   with duplicate labels"). Fix: prep appends a per-`(key, sale_date)` sequence suffix so
   every transaction record is unique.
4. **Filter operator name.** The model-group filter uses `"isin"`, not `"in"`
   (`["in", ...]` raised `Unknown operator in`). Fixed to `["isin", "bldg_type_kode", [...]]`.
5. **`bldg_year_built` referenced unconditionally.** The sales-scrutiny false-vacant
   heuristic reads `df_sales["bldg_year_built"]` with no guard. Originally the source was
   thought to have no year-built field, so prep emitted a `bldg_year_built = 0.0` column.
   **Superseded by the 2026-06-30 accuracy work** (see "Accuracy improvements" below): the
   source's `forstedato` *is* a usable year-built (~51% populated), so `bldg_year_built` is
   now derived from it (NaN where absent) and `bldg_age_years` IS now a model ind_var.
6. **`instructions` / `models` must be nested under `main`.** The code reads
   `modeling.instructions.main.run` and `modeling.models.main.<...>` (a flat `run` /
   `models.default` silently produces "No results generated"). Fixed to nest under `main`.
7. **`dep_vars` → `ind_vars`.** Model entries are read via `entry.get("ind_vars")`;
   `dep_vars` is a dead/legacy key nothing reads. Renamed the variable list to `ind_vars`.
8. **Spatial-lag feature name.** With time adjustment on, `get_sale_field()` returns
   `sale_price_time_adj`, so the spatial-lag feature is `spatial_lag_sale_price_time_adj`,
   not `spatial_lag_sale_price`. Updated the `ind_vars` entry accordingly.
9. **Ensemble instruction shape.** `ensemble` must be a dict
   (`{"type":"median","models":[...]}`), not a list — `get_ensemble_instructions` calls
   `.get()` on it. The ratio-study breakdowns only write a report when
   `out/models/<mg>/main/model_ensemble.pickle` exists, which requires running the ensemble,
   so `run_ensemble=True` is needed to get `out/.../reports/ratio_study.*`.
10. **`time_adjustment`** is read from `data.process.time_adjustment` (not
    `modeling.instructions`); moved it there (quarterly).

Notes left as-is (harmless): the loader warns about the `key_sale`/`dupes` subset and about
boolean NA handling for `valid_sale`/`vacant_sale` (defaults to `na_false`, which is correct).

## Model results (residential, holdout test set N=510; ensemble = median of MRA + LightGBM)

| Metric (holdout) | MRA | LightGBM | Ensemble |
|---|---|---|---|
| median_ratio | 1.12 | 1.12 | 1.09 |
| COD | 80.0 | 81.0 | 82.1 |
| COD (trimmed) | 54.7 | 51.9 | 53.2 |
| PRD | 1.57 | 1.56 | 1.56 |
| PRB | 11.8 | 8.2 | 10.6 |
| MAPE (untrimmed) | 0.90 | 0.92 | 0.90 |

Ratio-study report (study period 2023–2025, IAAO frame):
improved median ratio 1.47 (COD 88.0 untrimmed / 51.0 trimmed, N=50);
vacant median ratio 1.45 (COD 44.3 / 39.6 trimmed, N=37).

**Accuracy is poor by IAAO standards** (target COD ≤ 15, median ratio 0.90–1.10). This is
expected for a first end-to-end run: only ~2,549 modeling sales, a thin feature set (no
year-built / quality / condition), and `land_area_sqm` is the building *footprint*
(`bebygdareal`) as a proxy — there is no cadastral land polygon, so true lot size is absent.
The point of this build was a green, reproducible pipeline; tuning accuracy is future work
(add quality/condition/age fields, real lot area, more sales history, richer LightGBM
features).

## Accuracy improvements (2026-06-30)

Five targeted improvements were implemented on top of the baseline build. Pipeline still
runs end-to-end (`exit 0`), still `run: ["mra","lightgbm"]` + median ensemble. None of the
ten original fixes were regressed.

### What landed

1. **Building age (LANDED).** `prep_asker.py` now derives `bldg_year_built = year(forstedato)`
   (epoch-ms; ~51% populated, valid 1900–2023; NaN left where absent, guarded to 1800–2025).
   The dummy `0.0` column is gone. OpenAVMKit derives `bldg_age_years` at clean
   (`_do_enrich_year_built`: NaN/≤0 → age 0, then zero-filled — no crash; `bldg_age_years`
   and `bldg_year_built` added to `data.process.fill.zero`). `bldg_age_years` is now a
   LightGBM ind_var and is the **#2 most important real feature** (mean |contribution|
   ≈ 0.96M NOK on the test set, ahead of building area). It also activated the
   `flag_false_vacant` sales-scrutiny heuristic with real data (dropped 38 misclassified
   sales).
2. **More features + OSM distances (LANDED).** `bldg_type` (categorical) added to LightGBM
   ind_vars. OpenStreetMap distance enrichment **enabled and working in Norway** via
   `data.process.enrich.distances` with `parks`, `water_bodies`, `transportation` (railway),
   each `{ "enabled": true, "osm": true }`. **Gotcha found & fixed:** the top-level
   `distances.enabled` only gates the dispatcher; each *per-feature* config also needs its
   own `"enabled": true`, otherwise `OpenStreetMapService.get_features` returns empty
   ("No parks found") — the first run silently produced zero OSM features because of this.
   With it fixed: 420 parks, 499 water bodies, 168 transportation lines fetched; columns
   `dist_to_osm_parks` / `dist_to_osm_water_bodies` / `dist_to_osm_transportation` (auto-
   classified numeric via the `dist_to_` prefix rule) are 100% populated and all three
   contribute meaningfully (water 0.35M, parks 0.32M, transit 0.20M mean |contribution|,
   on par with lat/lon).
3. **Wider sales window (LANDED).** `use_sales_from` 2018 → **2010**, `test_sales_from`
   2023 → **2022**, `ratio_study.look_back_years` 2 → **3** (quarterly time adjustment kept).
   Modeling sales grew from ~2,549 to **2,901** (train 2,320 / holdout 581); the IAAO study
   frame N grew from 50 to **535**.
4. **Real lot area from Geonorge Teig WFS (LANDED 2026-06-30 — supersedes the earlier
   SKIP).** The prior attempt was abandoned over three concerns; all three are now solved
   and the real cadastral lot area is joined at **99.6% coverage**. See the dedicated
   "Real lot area (Geonorge Teig)" section below for the full method, coverage, and the
   controlled A/B that quantifies the effect. (The original SKIP rationale was: WFS
   504-timeout fetching all teigs at once; old kommune 3025 vs new 3203; many-to-many
   teig↔matrikkelenhet — paginated fetch, gnr/bnr/festenr join, and equal-split of shared
   teigs resolve each.)
5. **Vacant/improved split fixed (LANDED).** The old rule (`valid_sale & living==0`) wrongly
   flagged **~2,600 residential dwelling sales** as vacant whenever `bruksarealtilbolig` was
   merely missing (those sales had median price ~3.35M NOK and median footprint ~134 m² — they
   are improved, not vacant). New rule: `vacant_sale` is true only when the building is **not
   a residential dwelling type** (NS-3457 1xx set: garages/annexes/cabins/agri/commercial),
   OR `living==0 AND footprint<30 m²`. `vacant_sale` dropped from 4,246 → **2,075**, and the
   residential model group is now **6,759 improved / 0 vacant sales** (was 4,511 / 2,248).
   `valid_sale` count is unchanged (8,834), so no real sales were lost.

### New ratio study vs baseline

Two different frames matter and they diverge sharply once the window is widened:

| Frame | Metric | Baseline (2-yr window) | Improved (2010–2025) |
|---|---|---|---|
| **Holdout, time-adjusted price** (true out-of-sample accuracy) | ensemble median ratio | 1.09 | **1.09** |
| | ensemble COD (untrimmed) | 82.1 | **105** |
| | ensemble COD (trimmed 5%) | 53.2 | **49–51** |
| | N (holdout) | 510 | **581** |
| **IAAO report frame** (`ratio_study.md`, *nominal* price) | improved median ratio | 1.47 | **2.96** |
| | improved COD (untrimmed) | 88.0 | **67.2** |
| | improved COD (trimmed) | 51.0 | **66.5** |
| | N | 50 | **535** |

**Honest read:** the model is **well-calibrated** — its out-of-sample holdout median ratio
(prediction ÷ *time-adjusted* sale price) is **1.09**, essentially unchanged from baseline and
right at the IAAO 0.90–1.10 band; the new features (age, OSM, fixed vacant split) and the
2.9× larger N improved the **trimmed** holdout COD (53 → ~50) and the report-frame COD
(88 → 67). **The eye-popping `ratio_study.md` "improved median ratio 2.96" is a measurement
artifact, not model error:** `openavmkit/ratio_study.py:466` divides 2025-valuation-date
predictions by **raw nominal `sale_price`** (it does *not* use `sale_price_time_adj`), so
widening the window to 2010 mechanically inflates the median by ~15 years of Oslo-area house-
price appreciation. The baseline's 1.47 looked better only because its 2-yr window had less
accumulated inflation. On the *same time-adjusted* basis the model would land ~1.1 in both.

**COD is still far above the IAAO COD ≤ 15 target** (~49 trimmed). `land_area_sqm` is now
**real cadastral lot area** (Geonorge Teig, 99.6% coverage — see next section), no longer the
footprint proxy; but the feature set is still thin (no quality/condition) and the spatial lag
dominates the model, so the accuracy gain from real lot area is real-but-modest (it improves
calibration more than it cuts COD — quantified below). Quality/condition fields are now the
highest-value remaining future work.

## Real lot area (Geonorge Teig) — LANDED 2026-06-30

`land_area_sqm` is now the **true cadastral lot area** from Geonorge's open
"Matrikkelen – Eiendomskart Teig" WFS (CC BY 4.0, no token), replacing the `bebygdareal`
building-footprint proxy. The median jumps from ~162 m² (footprint) to ~1,539 m² (real lot)
— a fundamentally different signal.

### How the three prior blockers were solved

1. **Timeout → paginate.** New fetcher `data/no-asker/fetch_teig.py` pages the WFS
   `GetFeature` for `app:Teig` over the Asker bbox (EPSG:25833) with `count=1000` +
   `startIndex`, persisting each page to `teig_raw/page_*.xml` (resumable). All **65,086**
   teigs in the bbox download in ~66 pages / ~3 min with retry/backoff; no 504. (The default
   WFS order is stable across pages — verified zero overlap between consecutive pages — so
   `startIndex` paging is safe even though `ImplementsResultPaging=FALSE` in capabilities.)
2. **Kommune mismatch → join on stable gnr/bnr/festenr.** Confirmed the live WFS reports the
   **new 3203** while our buildings carry **old 3025**. gnr/bnr/festenr are stable within
   Asker, so the kommune prefix is ignored entirely and the join is on
   `(gardsnr, bruksnr, festenr)`. **seksjonsnr is deliberately NOT part of the key**: condo
   sections all share one physical teig, so every section of a building inherits the
   building's lot.
3. **teig↔matrikkelenhet many-to-many → sum, with equal-split for shared teigs.** Each teig's
   pre-computed area `teigareal/Areal/lagretBeregnetAreal` (m²) is attributed to every distinct
   `(gnr,bnr,festenr)` it lists; a teig flagged `teigMedFlereMatrikkelenheter` (only **354** of
   65,086, touching 717 matrikkelnummer) splits its area **equally** among the matrikkelnummer
   sharing it (the cadastre records no per-unit share) and sets an `any_shared_teig` flag.
   Area is then **summed per matrikkelnummer** across all its teigs (6,896 properties span >1
   teig). Output: `data/no-asker/teig_lot_area.parquet`, 51,773 matrikkelnummer rows.

### Wiring + coverage

`prep_asker.py` LEFT-JOINs `teig_lot_area.parquet` on `(gardsnr, bruksnr, festenr)` and sets
`land_area_sqm` = real lot area where matched, else falls back to the `bebygdareal` proxy. A
new boolean `land_area_is_real` flags coverage. **Coverage: 19,356 / 19,437 building rows =
99.6%** (residential model group 99.4%); the ~81 unmatched are festegrunn/seksjon edge cases.
Note `land_area_gis_sqm` stays 0 (points have no polygon), so `_basic_geo_enrichment` never
overwrites the real value.

### Effect on accuracy (the honest part)

The **report-frame** `ratio_study.md` median ratio is essentially unchanged (**2.96 → 2.95**,
COD 67→67.5) — expected, because that frame divides by *raw nominal* price and is dominated by
~15 yr of price appreciation, not by lot area. The honest effect shows in the **holdout**
(time-adjusted) frame:

| Holdout (time-adj target), full-pipeline finalize | Footprint baseline | Real lot area |
|---|---|---|
| ensemble median_ratio (trimmed) | 1.09 | **1.04** |
| ensemble COD (trimmed) | ~50 | **49.3** |
| Study-set ensemble COD (trimmed) | — | **38.4** |

A **controlled A/B** (identical features + train/test split, only `land_area_sqm` swapped
footprint↔real, same LGBM seed) isolates the lot-area effect cleanly:

| A/B arm (holdout, time-adj) | median_ratio | COD (trimmed) |
|---|---|---|
| footprint proxy | 1.079 | 46.0 |
| **REAL cadastral lot** | **1.061** | **45.8** |

**Read:** real lot area improves **calibration** (median ratio moves toward the IAAO 0.90–1.10
center) and is a genuinely informative feature — **#3–4 ranked** in LightGBM (mean
|contribution| ≈ 0.44M NOK on the test set, ahead of the OSM distances), where the footprint
proxy was negligible. But the **trimmed COD barely moves (46.0 → 45.8)** because the spatial-lag
feature (neighbour sale prices, mean |contribution| ≈ 5.96M) already absorbs most location/lot
signal. So the change is **real but not material** to headline COD — it makes the model honest
(true lot size, not a footprint stand-in) more than it makes it dramatically more accurate.

### Re-fetch / re-run

```bash
cd /home/apatshe/personal/housing/openavmkitPatrick
.venv/bin/python notebooks/pipeline/data/no-asker/fetch_teig.py   # WFS -> teig_lot_area.parquet (resumable)
.venv/bin/python notebooks/pipeline/data/no-asker/prep_asker.py   # joins real lot area, prints coverage %
# value-only change in land_area_sqm: nuke value-dependent caches + saved LGBM params first
rm -f notebooks/pipeline/data/no-asker/cache/*.json notebooks/pipeline/data/no-asker/cache/*he_id.* \
      notebooks/pipeline/data/no-asker/out/models/residential/main/lightgbm_params.json
cd notebooks/pipeline && ../../.venv/bin/python data/no-asker/run_pipeline.py
```

## Output paths (under `notebooks/pipeline/data/no-asker/out/`)

- Per-model predictions/params/contributions:
  - `out/models/residential/main/mra/` — `pred_{universe,sales,test}.{csv,parquet,pkl}`, `params.csv`, `contributions_*.csv`
  - `out/models/residential/main/lightgbm/` — same set + `params_*.csv`, `lightgbm_params.json`, `../lightgbm_params.json`
  - `out/models/residential/main/ensemble/` — `pred_*`, `params_*`, `contributions_*`, `ensemble_meta.json`
  - `out/models/residential/main/model_ensemble.pickle`
- Universe roll: `out/models/all_model_groups/universe.{csv,parquet}`
- Ratio-study report: `out/models/residential/reports/ratio_study.{md,html}`
- Train/test keys: `out/models/residential/_data/{train,test}_keys.csv`
- Time-adjustment schedule: `out/time_adjustment/residential/time_adjustment_schedule.csv`
- Sales-scrutiny reports: `out/sales_scrutiny/residential/sales_scrutiny_{improved,vacant}.{md,html}`
- QGIS-inspection layers: `out/look/{1-assemble,2-clean}-{universe,sales,sales-hydrated}.parquet`
- Inter-stage handoff: `out/1-assemble-sup.pickle`, `out/2-clean-sup.pickle`
- Checkpoints: `out/checkpoints/*.pickle`

## How to re-run

```bash
cd /home/apatshe/personal/housing/openavmkitPatrick
.venv/bin/python notebooks/pipeline/data/no-asker/prep_asker.py
cd notebooks/pipeline
../../.venv/bin/python data/no-asker/run_pipeline.py
```

To do a fast MRA-only run, set `modeling.instructions.main.run` to `["mra"]` and the
ensemble `models` to `["mra"]` in `in/settings.json`.
