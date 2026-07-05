# Eiendomsverdi / Eiendom Norge insight hooks for the portfolio site

Research date: 2026-06-30. Goal: map what Eiendomsverdi AS and Eiendom Norge
publish and emphasise to the housing data we already hold, so the portfolio
site can carry a genuine INSIGHT panel framed in industry terms, not just raw
model metrics. All proposed hooks are checked for buildability against the
actual parquet files in `data/`.

---

## 1. What Eiendomsverdi / Eiendom Norge publish and emphasise

Eiendom Norge's monthly house-price statistics are a collaboration between
**Eiendom Norge**, **Eiendomsverdi AS** (the AVM and data company that does the
computation) and **Finn.no** (the listing source). Eiendomsverdi also runs its
own AVM products for banks, brokers, valuers and the public sector, and is a
member of the **European AVM Alliance (EAA)**.

### Key published terms and what they mean

| Norwegian term | English | Meaning / how it is computed |
|---|---|---|
| **Boligprisindeks** | House-price index | Index with base 100; controls for composition so the reported change applies to *comparable* dwellings. Built on a refinement of the **SPAR method** (Sales Price Appraisal Ratio): stage 1 fits a **hedonic regression** on dwelling characteristics (boligtype, storrelse, etasje, tomtestorrelse, byggear, eieform, beliggenhet), stage 2 takes the **median ratio** of actual sale price to model-predicted value. A move from index 173 to 176 = +1.7%. |
| **Nominell prisendring** | Nominal price change | The raw month-on-month index change, not adjusted for season or inflation. A headline "Nokkeltall" each month. |
| **Sesongjustert prisendring** | Seasonally adjusted price change | The same change after removing recurring seasonal pattern using **X-11-ARIMA**. Eiendom Norge emphasises this heavily because the Norwegian market has a strong, predictable seasonal cycle and the seasonally adjusted figure is the one they call the "underlying" development. A headline "Nokkeltall" each month. |
| **Prisutvikling hittil i ar** | Price development year-to-date | Cumulative nominal change since January. Headline figure. |
| **Kvadratmeterpris** | Price per square metre | Average NOK/m2 for an area. Anchors prices to a level for a region at a time; the report notes it can be distorted by composition (different dwelling mixes between two months), which is exactly why the *index* is the preferred change measure. |
| **Gjennomsnittlig omsetningstid / formidlingstid / liggetid** | Average time to sell / days on market | Days from listing to sale. Headline figure (e.g. 42 days in May 2026). Driven partly by seasonality (e.g. July holiday slowdown). |
| **Antall solgte boliger** | Number sold | Monthly transaction count and year-on-year comparison (e.g. 10,702 sold in May 2026, -8.5% y/y). |
| **Antall til salgs / lagt ut for salg** | Number listed / put up for sale | Supply side (e.g. 14,438 listed in May 2026, -9.7% y/y). |
| **Prisantydning vs salgssum** | Asking vs achieved price | The spread between the listed asking price and the price actually paid (e.g. "homes sold on average 0.7% below asking in December"). Reported in commentary; needs listing data. |

### Regional structure
National index = transaction-weighted average of **seven** regional indices
(Agder/Rogaland, Viken/Oslo, Innlandet, Midt-Norge, Nord-Norge,
Vestfold/Telemark, Vestlandet), weighted on the last 24 months of sales. They
also publish per-city series.

### AVM accuracy language Eiendomsverdi / the industry uses
Eiendomsverdi does not splash a single hit-rate number on its public homepage,
but it is an **EAA member**, and the EAA standard defines the exact vocabulary
the AVM industry reports accuracy in. The **European Standards for Statistical
Valuation Methods** require every bulk test report (at least quarterly) to
include:

- **Hit Rate** (share of properties the model could value at all);
- **Median Error**;
- **Average Absolute Error**;
- **Percentage of Results within FSD** (Forecast Standard Deviation; FSD 0.10 means ~68% chance true value is within +/-10% of the estimate);
- **Percentage of Results within 10% and 20% of Benchmark Value** -- the **PE10 / PE20** buckets;
- segmented by Property Type, Geographic Area, Price Range and Confidence Measure.

The widely cited **Kirchmeyer benchmark** is that a usable AVM should put at
least **50% of valuations within +/-10%** of the sale price (PE10 >= 50%). A
public Norwegian source frames the same idea in plain terms: automatic
valuations "often deviate 10-20%" and are best treated as "a first pointer, not
a basis for sale or refinancing". That honest tone is the right register for
our own accuracy panel.

### Where methodology is public
- Eiendom Norge "Om statistikken": https://eiendomnorge.no/boligprisstatistikk/om-statistikken/
- Eiendom Norge monthly statistics + Nokkeltall: https://eiendomnorge.no/boligprisstatistikk/
- Eiendom Norge monthly report archive: https://eiendomnorge.no/boligprisstatistikk/statistikkbank/rapporter/manedsrapporter/
- Eiendomsverdi AS: https://home.eiendomsverdi.no/
- European AVM Alliance, key requirements: https://www.europeanavmalliance.org/en/eaa-avm-label-accreditation/key-requirements.html
- European AVM standards overview: https://www.europeanavmalliance.org/en/european-avm-standards.html

---

## 2. What we can credibly REPLICATE on our data

Data on hand:
- `data/matrikkelbygg_salg.parquet` -- Asker, 19,437 building rows. Arms-length
  dwelling sales via `sistefrittsalgdato` + `sistefrittsalgeiendomkjopesum`
  (the "last free-market sale", which is what Eiendom Norge means by *Fritt
  salg*), `bruksarealtilbolig` (living BRA), `bygningstype`/`bygningstypekode`,
  `antallboenheter`, geometry.
- `data/tricity_{oslo,bergen,trondheim}.parquet` -- OsloMet 100 m grid,
  ~2016, with a `...Kvadratmete(r)` price-per-m2 column per cell.
- openavmkit ensemble holdout predictions:
  `openavmkitPatrick/notebooks/pipeline/data/no-asker/out/models/residential/main/ensemble/pred_test.parquet`
  (581 rows, columns `prediction`, `sale_price`, `sale_price_time_adj`,
  `prediction_ratio`).

### CRITICAL data-prep note (price per m2)
The parquet is one row **per building**, so for multi-unit blocks
`bruksarealtilbolig` is the whole building's living area while the sale price is
a single transaction. Dividing the two for apartment blocks gives nonsense
(e.g. a 2020 "median" of 4,073 NOK/m2, lower than 1990). **Filter to
single-dwelling buildings (`antallboenheter == 1`) and residential
`bygningstypekode` 111-146**, with price > 100,000 NOK and BRA in 15-600 m2,
then trim NOK/m2 to 2,000-250,000. That yields a clean, monotonic series of
**N = 2,037** transactions, dated 1989-2023, with good annual coverage from the
late 1990s on.

### Hook A -- Long-run price/m2 growth and CAGR (mirrors Boligprisindeks / kvadratmeterpris) -- BUILDABLE, STRONG
- **Mirrors:** Eiendom Norge's *kvadratmeterpris* level series and the *boligprisindeks* idea of long-run appreciation.
- **Computation:** clean single-unit set above; `ppm2 = sistefrittsalgeiendomkjopesum / bruksarealtilbolig`; median NOK/m2 per year; rebase to an index = 100 in a base year if framing as an index. CAGR from a 3-year smoothed early window (1990-92) to a 3-year late window (2020-22).
- **Result on our data:** median NOK/m2 rose from **~5,478 (1990-92)** to **~47,315 (2020-22)** -- an **8.6x** increase, **CAGR ~7.5% per year over ~30 years**.
- **Honest caveats:** nominal only (we have no CPI deflator loaded, so we cannot show real/inflation-adjusted growth -- SSB's CPI would be needed); this is a simple median, not a composition-controlled hedonic index, so it is a *level* story like kvadratmeterpris, not a true index; single-dwelling homes only (apartments excluded by design).
- **Customer one-liner:** "A typical detached home in Asker has grown about 7.5% a year in price per square metre since the early 1990s, roughly an eight-fold rise in nominal terms."

### Hook B -- Seasonality of sales VOLUME (mirrors the seasonal-adjustment emphasis) -- BUILDABLE (volume), PARTIAL (price)
- **Mirrors:** Eiendom Norge's heavy emphasis on seasonality and X-11-ARIMA; the point that you must control for season to see the underlying trend.
- **Computation:** from the clean dated set, share of transactions by month and by quarter.
- **Result on our data:** sales are strongly seasonal -- **Q3 = 32% of the year's sales, Q1 = 19%**. By month, July (~12%) and Aug-Oct (~10% each) dominate; Feb (~5%) is the trough.
- **Buildable vs not:** the *volume* seasonality is clean and tells the Eiendomsverdi story well. Seasonality of *price* is NOT cleanly buildable from a raw monthly median -- our per-month NOK/m2 is non-monotonic and noisy because it mixes 30 years of trend into each month; isolating a price-season effect would need detrending (a mini X-11-ARIMA / year-fixed-effects model), which is more than the dataset comfortably supports at N=2,037. Recommend presenting **volume seasonality** and using it to *explain why Eiendomsverdi seasonally adjusts prices*, rather than claiming a price-season number.
- **Customer one-liner:** "Roughly a third of Asker's home sales happen in the summer quarter and only a fifth in winter, which is exactly why national statistics seasonally adjust prices before reporting the underlying trend."

### Hook C -- Cross-city price/m2 gap (mirrors regional/by differences + kvadratmeterpris) -- BUILDABLE, STRONG
- **Mirrors:** Eiendom Norge's regional and per-city kvadratmeterpris comparisons.
- **Computation:** median of the `...Kvadratmete(r)` grid-cell column per city (trim 5,000-300,000 NOK/m2); express each as a % of Oslo. Add Asker's 2015-17 single-unit median for a fourth point.
- **Result on our data (~2016):** Oslo **61,097 NOK/m2** (100%); Trondheim **34,551** (57%); Bergen **32,747** (54%); Asker (detached, 2015-17) **~33,585** (~55%).
- **Honest caveats:** different vintage and aggregation than Asker (city grids are ~2016 medians across all dwelling types; Asker figure is detached-only transactions), so frame as "around 2016" and "Oslo costs roughly twice as much per square metre as Bergen, Trondheim or suburban Asker," not a precise same-basis ratio.
- **Customer one-liner:** "Around 2016, a square metre in central Oslo cost roughly twice what it did in Bergen, Trondheim or Asker."

### Hook D -- AVM accuracy as an industry-style hit-rate (mirrors EAA PE10/PE20) -- BUILDABLE, with HONEST framing
- **Mirrors:** the EAA / Kirchmeyer **PE10 / PE20** hit-rate and median-error vocabulary -- the actual language Eiendomsverdi's industry reports accuracy in, which is more relatable to a non-IAAO audience than COD.
- **Computation:** from the 581-row ensemble holdout, `error = |prediction - sale_price_time_adj| / sale_price_time_adj`; PE10 = share with error <= 10%, PE20 = share <= 20%; median ratio = median(prediction / sale_price_time_adj).
- **Result on our data (vs time-adjusted price, N=581):** median ratio **1.095** (well-calibrated, inside the IAAO 0.90-1.10 band); **PE10 = 15.3%**, **PE20 = 27.2%**; median absolute error ~45%. Against *nominal* price the numbers are worse (PE10 8.6%, PE20 15.7%, median ratio 1.83) because nominal price mixes in years of appreciation -- always quote the time-adjusted version.
- **Honest read:** the model is **well-centred but high-dispersion**. Its PE10 of ~15% is far below the EAA/Kirchmeyer "at least 50% within +/-10%" benchmark a commercial AVM like Eiendomsverdi targets. This is consistent with the build's trimmed COD ~49 vs the IAAO target of <=15. The right framing is educational and honest: a transparent open-source pipeline on sparse public cadastral data lands roughly where the industry warns auto-valuations sit ("often 10-20% off, a first pointer not a basis for sale"), and shows *exactly the metrics* a regulated AVM must report. Do NOT advertise this as competitive accuracy.
- **Customer one-liner (honest):** "Measured the way the AVM industry reports accuracy, this model gets about 27% of homes within +/-20% of the sale price and is well-centred (median estimate within ~10% of true), but it is a long way from the 50%-within-10% bar a commercial valuation service like Eiendomsverdi targets -- a fair illustration of what an open pipeline on public data can and cannot do."

### NOT buildable (flag and skip)
- **Prisantydning vs salgssum** (asking vs achieved): we have no listing/asking-price data. Skip.
- **Formidlingstid / omsetningstid / days on market**: no listing dates, only sale dates. Skip.
- **Antall usolgte / til salgs** (unsold / on-market supply): no listing inventory. Skip.
- **True seasonally adjusted price index (X-11-ARIMA)**: feasible only as a heavy detrending exercise at small N; not recommended as a headline. Present volume seasonality instead (Hook B).
- **Real (inflation-adjusted) prices**: not buildable until an SSB CPI series is added; until then all growth figures must be labelled *nominal*.

---

## 3. Recommended panels (top 2)

### Panel 1 -- "Thirty years of price growth in Asker" (Hook A)
- **Metric:** median price per square metre per year for single-dwelling arms-length sales, plus headline CAGR.
- **Headline values:** ~5,500 NOK/m2 (early 1990s) to ~47,000 NOK/m2 (early 2020s); about 7.5% per year; roughly eight-fold in nominal terms.
- **Framing text (UK English, no em dashes):** "Eiendom Norge and Eiendomsverdi publish a national house-price index every month. We cannot rebuild their composition-controlled index from public cadastral data, but we can show the long-run level it tracks. Using arms-length sales of single dwellings in Asker, the median price per square metre has risen from around 5,500 kroner in the early 1990s to around 47,000 kroner in the early 2020s, a compound growth rate of about 7.5 per cent a year. These figures are nominal and are not adjusted for inflation."
- **Computation steps:**
  1. Load `data/matrikkelbygg_salg.parquet`; parse `sistefrittsalgdato` (epoch ms) to dates.
  2. Keep `bygningstypekode` in 111-146 and `antallboenheter == 1`.
  3. Keep `sistefrittsalgeiendomkjopesum > 100000` and `bruksarealtilbolig` in 15-600; compute `ppm2`; trim to 2,000-250,000; keep years 1988-2023.
  4. Median `ppm2` per year -> line chart. CAGR = (mean of 2020-22 / mean of 1990-92) ^ (1/30) - 1.

### Panel 2 -- "Why the headline number is seasonally adjusted" (Hook B), with Hook D as an honest sidebar
- **Metric:** share of sales by quarter/month; pair with a short, honest AVM accuracy line.
- **Headline values:** Q3 = 32% of sales, Q1 = 19%; AVM sidebar: well-centred (median ratio ~1.10) but only ~27% of holdout sales within +/-20%.
- **Framing text (UK English, no em dashes):** "Norwegian home sales follow a strong seasonal rhythm. In our Asker data, almost a third of sales happen in the summer quarter and only a fifth in winter. That is why Eiendom Norge and Eiendomsverdi seasonally adjust prices with the X-11-ARIMA method before reporting the underlying trend, so a quiet February is not mistaken for a falling market. Our own automated valuation model is reported the way the AVM industry reports accuracy. It is well centred, with the typical estimate within about ten per cent of the true price, but only around a quarter of homes land within twenty per cent. That is honest about the limits of an open pipeline built on sparse public data, and well short of the fifty-per-cent-within-ten-per-cent bar a commercial service such as Eiendomsverdi aims for."
- **Computation steps (seasonality):** from the clean dated set, group by `month` and by quarter; report shares. (Optional: split early vs recent decade to show the pattern is stable.)
- **Computation steps (AVM sidebar):** load the ensemble `pred_test.parquet`; `err = |prediction - sale_price_time_adj| / sale_price_time_adj`; PE10 = mean(err<=0.10), PE20 = mean(err<=0.20); median ratio = median(prediction / sale_price_time_adj). Always quote the time-adjusted version, not nominal.

---

## Source links (methodology being mirrored)
- Eiendom Norge, Om statistikken (SPAR/hedonic, X-11-ARIMA, regions, kvadratmeterpris vs index): https://eiendomnorge.no/boligprisstatistikk/om-statistikken/
- Eiendom Norge, monthly statistics and Nokkeltall: https://eiendomnorge.no/boligprisstatistikk/
- Eiendom Norge, monthly report archive: https://eiendomnorge.no/boligprisstatistikk/statistikkbank/rapporter/manedsrapporter/
- Eiendomsverdi AS (products, EAA membership, real-time prices): https://home.eiendomsverdi.no/
- European AVM Alliance, key requirements (Hit Rate, Median Error, PE10/PE20, FSD): https://www.europeanavmalliance.org/en/eaa-avm-label-accreditation/key-requirements.html
- European AVM standards overview: https://www.europeanavmalliance.org/en/european-avm-standards.html
- Industry framing of AVM deviation ("often 10-20%", "first pointer, not a basis for sale"): https://www.ddbb.no/nar-algoritmen-bestemmer-boligprisen-en-risiko-mange-ikke-ser/
