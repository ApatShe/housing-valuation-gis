# Asker Mass Appraisal vs IAAO 2025 *Standard on Ratio Studies* (Exposure Draft, Sept 2025)

**Date:** 2026-06-30
**Standard read:** `2025_Ratio_Studies_Exposure_Draft.pdf` (full text, 5,335 lines extracted).
**Our work reviewed:** `run_pipeline.py` + `in/settings.json`; `out/models/residential/reports/ratio_study.md`; `openavmkit/ratio_study.py` + `openavmkit/utilities/stats.py`; `notes/asker-build-summary.md`; `apatshe.github.io/data/model_scorecard.json` + `index.html` + `js/viz.js`.

**Verdict scale:** REINFORCED (standard backs us) / NO CHANGE (neutral) / MISSED NUANCE (we overlooked something we should add) / MORE FRAGILE (the standard exposes a real weakness).

---

## Bottom line up front

Our *engineering* is sound and our *headline honesty* (holdout ratio ≈1.04, "right on average, not yet consistent per home," COD flagged as far above target) survives the 2025 standard well. The standard actually **reinforces** several choices: median as the level measure, IQR-based ratio trimming, bootstrap confidence intervals, time-adjusting sales, the 80/20 holdout being the legitimate accuracy frame, and the explicit sales-chasing caveat.

But the standard exposes four real soft spots, in priority order:

1. **The published `ratio_study.md` is not a valid IAAO ratio study.** It divides 2025-dated predictions by **raw nominal `sale_price`** (`ratio_study.py:466`), producing a median ratio of 2.95. The standard requires sales to be time-adjusted to the valuation date (§4.2, §5.2, §13.3.1, Definitions p.118). The 2.95 figure is a category error in the IAAO frame, not a model result. **MORE FRAGILE** until the report frame is fixed or relabelled.
2. **We compute PRD and PRB but the IAAO report omits vertical equity entirely, and we don't compute the 2025 draft's new primary measure, the Vertical Equity Indicator (VEI).** The 2025 draft elevates VEI to *the* preferred vertical-equity test (§8.2.1, §11.2.5) — this is the single biggest *new* thing in the 2025 draft. **MISSED NUANCE.**
3. **N≈50 in the original study window was below what the standard treats as reliable**; we already fixed this by widening to N≈535, which is exactly the standard's prescribed remedy (§9.3). But our CIs are wide and we should *say so*. **REINFORCED (after the fix), with a reporting gap.**
4. **PE10 / "within ±10%" is not an IAAO ratio-study metric.** It's an AVM/EAA convention. The standard's accuracy vocabulary is COD, median ratio, VEI/PRB, MdAPE. Presenting PE10 next to "IAAO-standard" slightly overstates IAAO alignment. **MISSED NUANCE (minor).**

Everything below is the per-point detail.

---

## What is genuinely NEW in the 2025 draft (vs the 2013 Standard on Ratio Studies)

These matter because some are things we don't yet do:

- **Vertical Equity Indicator (VEI)** is introduced as the *primary, preferred* vertical-equity measure with a formal hypothesis test ("VEI Significance"), a ±10% acceptance band, and prescribed percentile grouping by sample size: halves for 20–50 obs, quartiles for 51–500, deciles for ≥501 (§8.2.1, §11.2.5, demo report Table 6 line 1610). PRD/PRB are demoted to "Additional Vertical Equity Measures" (Appendix E) and the draft is explicit that **a *suite* of vertical-equity tests should be reported**, not one (§8.2.2). PRB is preferred over PRD where you must pick (Appendix E; PRB "less sensitive to market value proxy outliers than the PRD"; PRD "can be biased toward regressivity").
- **A whole new framework for AVM-based / "independent value estimate" ratio studies** (§4.4.1, §13.5, Appendix A) with the AMR-vs-ASR distinction (assessment-to-model-value ratio vs assessment-to-sale-price ratio) — directly relevant to us because *we are the AVM*.
- **Explicit treatment of model overfitting as functionally equivalent to sales chasing** (§8.1, §11.2, Appendix B.5): "Various forms of model overfitting can have the same practical effect of sales chasing." The draft now spells out a recommended detection design: a *second, structurally different* model (e.g., "linear regression versus gradient boosting"), ideally by a separate analyst, with independent data handling (Appendix B.5, lines 3204–3218). We happen to run MRA *and* LightGBM, which maps onto this almost exactly.
- **COD-floor warning formalised**: CODs < 5.0 are "suspect" and flagged as possible sales chasing / overfitting / non-representative samples (§11.2, Table 7 footnote line 1700). (Not our problem — ours is ~49 — but worth knowing the floor exists.)
- **Emerging/blighted/distressed market COD tables** with much wider allowances (Table 8): emerging-market residential improved COD up to **35.0**. This is a potentially relevant honest framing lever for us (see point 2 below).
- **Minimum-achievable-COD reasoning** tied to sales-chasing detection (Appendix B.4, Table 13): a COD of ~4% is generally considered unachievable in normal markets.

---

## Point-by-point evaluation

### 1. Sample adequacy / representativeness — VERDICT: REINFORCED (after the fix), with a residual reporting gap

**What the standard says.** §4.2.1 (Minimum Requirements): *every* ratio study must include measures of level, uniformity, **and confidence intervals**. §9 (Small Samples): point estimates alone are inadequate for small samples; CIs *must* be used to reflect sample error; small N is remedied by (1) extending the sales period (with time adjustment), (2) re-stratification/combining strata, (3) validating previously rejected sales, (4) imputing from similar strata, (5) independent value estimates (§9.3). The standard sets **no hard minimum N**, but it is explicit that adequacy is judged by whether the confidence intervals are narrow enough to support a conclusion (§9.1).

**What we did.** The original window had N≈50 improved sales; we widened `use_sales_from` to 2010, `look_back_years` to 3, growing the IAAO-frame N to **535** and the holdout to 581. We compute bootstrap 95% CIs (`RatioStudyBootstrapped`, 10,000 iterations) and the report *does* print "COD 95% conf. range" (e.g., 55.5–81.9 untrimmed).

**Read.** Widening the window is *exactly* the standard's §9.3 remedy #2 ("often the most practical and effective approach"), so the move from N≈50 to N≈535 is squarely sanctioned — REINFORCED. N≈50 was genuinely on the thin side: the standard would have demanded we lean on CIs rather than point estimates, and our CIs at N≈50 were very wide (build-summary baseline: improved COD 88 untrimmed at N=50). Two residual gaps: (a) the report prints COD CIs but **not median-ratio CIs**, and §4.2.1 + §11.1.2 want a CI on the *level* statistic specifically (a noncompliance finding on level requires a CI or hypothesis test). (b) We have not stated a **representativeness argument** (§5.3): our sample is open-market dwelling sales 2010–2025; we should note whether sold dwellings resemble the unsold population, and that we deliberately *excluded* interior condition/quality (we don't have it) — which §5.3 item 2 actually rewards, because using sale-only characteristics would *undermine* representativeness.

**Fix.** Add a median-ratio CI to the report. Add a one-paragraph representativeness statement (§10.1.1 narrative requirement). State N explicitly next to every headline figure.

---

### 2. Uniformity (COD ≈49) — VERDICT: REINFORCED (computation is correct), but our honest framing should cite the *right* threshold table

**What the standard says.** COD is "the most useful measure of variability" (§8.1.1), computed as mean absolute deviation from the median ÷ median × 100. Residential-improved target COD range is **5.0–15.0** in normal markets (Table 7), but **5.0–35.0 in emerging markets** (Table 8). §11.2 stresses COD is a *point estimate* and "should not be accepted as proof of assessment uniformity problems" for small samples — proof needs CIs / bootstrap.

**What we did.** `calc_cod` (stats.py:122) implements the IAAO formula *exactly* (verified line by line). Our trimmed COD ≈49 (holdout) / 66.5 (report frame, improved).

**Read.** The COD math is textbook-correct — REINFORCED on method. The honest read is: **~49 is roughly 3× the normal-market ceiling (15) and well above even the emerging-market ceiling (35).** Our scorecard already flags this with a warning marker and "IAAO target ≤ 15," which is honest. One *defensible* nuance we're missing: Norway is arguably an **"emerging market" in the IAAO §11.2.4 sense** — not economically, but because it has *no functioning assessment infrastructure for this purpose*: no cadastral sale-condition codes, no quality/condition fields, sale underreporting risk, thin public characteristic data. Table 8 would set the bar at 35, not 15. This does **not** rescue a 49, but it reframes "we're 3× over" into "we're ~1.4× over the *applicable* ceiling for a market with this data maturity" — which is both more accurate and more honest about *why* the COD is high (missing features, not broken method). We should not use this as an excuse, but we should cite the correct table.

**Caveat the standard raises that we should surface:** the report's COD CIs are huge (55.5–81.9). Per §11.2, we therefore cannot claim a *precise* COD; we can only say "COD is high with wide uncertainty." Our build-notes get this right; the public copy should too.

**Fix.** In the report narrative, cite Table 8 (emerging-market) as the arguably-applicable standard and justify why, while keeping Table 7 (15) as the aspirational target. Keep the warning marker.

---

### 3. Vertical equity (PRD, PRB, and the new VEI) — VERDICT: MISSED NUANCE (the biggest single gap)

**What the standard says.** Vertical equity is half of "uniformity" and **must be computed and examined** (§8.2, §11.2.5 principles line 1122). The 2025 draft makes **VEI the preferred primary measure** (§8.2.1, §11.2.5), with PRB and PRD demoted to "additional" measures (Appendix E), and recommends reporting a **suite** of tests (§8.2.2). PRB range should be −0.05 to +0.05 (Definitions p.118; outside −0.10/+0.10 is unacceptable). PRD: 0.98–1.03 acceptable.

**What we did.** `openavmkit` **does compute PRD and PRB** (and trimmed variants, with CIs) — confirmed in `stats.py:calc_prb`/`calc_prd` and `RatioStudy.__init__`. The build-summary holdout table reports them: PRD ≈1.56, PRB ≈8–12. **But:**
- The published `ratio_study.md` surfaces only median ratio, COD, and COD CI — **no PRD, no PRB, no VEI at all.**
- `openavmkit` does **not** compute the new VEI (the percentile-group median test with VEI Significance). It is absent from the codebase.
- Our reported PRD ≈1.56 and PRB ≈8–12 are **wildly out of bounds** (PRD should be ~1.0; PRB should be ±0.05). On their face these scream extreme regressivity — but they are computed on the same data whose COD is ~49, so they are dominated by the same noise; with a holdout median ratio of 1.04 the *level* is fine, so the PRD/PRB blowout is more a symptom of dispersion + the price-tier instability visible in the report breakdown (median ratios swinging 0.9 → 4.9 across price tiers) than of a clean regressive tilt. Either way, **the standard says we must report and confront this, and we currently hide it from the public.**

**Read.** This is the clearest place we **missed a nuance**. The 2025 draft's headline change is VEI, and we report *no* vertical-equity measure publicly while the ones we do compute (PRD 1.56, PRB ~10) are far out of tolerance. Omitting them isn't dishonest given how prominently we flag COD, but it is incomplete by the standard's *minimum requirements* (§4.2.1 wants "price-related biases" in the exhibit list, §10.1.2 line 1496). And the price-tier breakdown in our own report (median ratio 4.9 at the bottom tier, 1.0 at the top) is a textbook regressive pattern that VEI exists to quantify.

**Fix (prioritised):**
- (a) Add PRD and PRB (already computed) to the published `ratio_study.md`. Cheap, immediate, and required by §10.1.2.
- (b) Implement VEI (§8.2.1 algorithm is fully specified: equal-weight proxy = 0.5·SP + 0.5·(AV/median ratio), percentile groups by N, first-vs-last group median difference scaled by overall median, with the CI-overlap significance test). This is the single highest-value standards-conformance addition. ~Half a day given the bootstrap CI machinery already exists.
- (c) In the public copy, add one honest line: "Vertical equity is also out of tolerance — lower-priced homes are over-valued relative to higher-priced ones — consistent with the high COD." Don't bury it.

---

### 4. Outlier trimming — VERDICT: REINFORCED (our trimming matches the standard almost exactly)

**What the standard says (Appendix C).** Identify outliers via **IQR fences** (1.5×IQR standard, 3.0×IQR extreme) on the **ratios** (Appendix C.1, lines 3258–3271); a **log transform of ratios before IQR is advisable** because the distribution is right-skewed (C.1 line 3268). Trimming must happen **after** sales validation and **only once** (§13.3.3.5 line 2390). **Max trim: 10% (20% extreme) for small samples, 5–10% for large** (C.5 line 3385). Arbitrary fixed cutoffs (e.g., "drop everything <50% or >150%") "tend to distort results and should not be employed" (C.4 line 3295). Trimmed and untrimmed stats are not comparable and the trimming method must be stated (C.4, C.6).

**What we did.** `trim_outliers` / `trim_outlier_ratios` (stats.py:390) computes Q1/Q3/IQR, fences at 1.5×IQR, and crucially **trims on the ratio** (`RatioStudy.__init__` calls `stats.trim_outlier_ratios(predictions, ground_truth)` — the ratio, not the sale price — line 114). It caps at `max_percent` (default 0.10 = 10%) and, if IQR would exceed the cap, **falls back to a symmetric quantile trim** to stay within the cap. We report both trimmed and untrimmed everywhere.

**Read.** This is a strong **REINFORCED**. The method is the IAAO Appendix C method: IQR fences on ratios, 1.5× factor, 10% cap matching C.5's small-sample limit, no arbitrary fixed cutoffs, trimmed+untrimmed both shown. It does **not** bias COD downward improperly — the cap prevents over-trimming (which §8.1 warns produces artificially low COD), and at COD≈49 we're nowhere near the over-trimming danger zone. Two minor nuances:
- We do **not** apply the recommended **log transform before IQR** (C.1). For a right-skewed ratio distribution this means we trim slightly more high ratios and fewer low ones than IAAO's preferred procedure. At our dispersion it barely matters, but it is a documented deviation. MISSED NUANCE (very minor).
- The **symmetric-quantile fallback** when IQR exceeds the cap is a *reasonable* engineering choice but is **not** the IAAO-sanctioned procedure (IAAO would have you keep the IQR fences and then only remove up to the cap of the *most extreme* flagged ratios, per C.5 line 3403–3405: "subject to the maximum trimming limits"). Symmetric quantile trimming can remove non-outlier ratios on the tighter side. Again, immaterial at COD≈49, but worth a footnote.

**Separately — sales-scrutiny drop (354 rows) is NOT the ratio trim.** The pipeline's `run_sales_scrutiny` drops cluster/heuristic outlier *sales* before modeling (build-summary stage 2). That is a *sales-validation* step (§4.3, Standard on Verification & Adjustment of Sales), which the standard says must precede trimming and is *separate* from ratio trimming — so doing both is correct and does not constitute double-trimming of the ratio sample. Good.

**Fix.** Add the log transform before IQR (or document why not). Document the symmetric fallback as a deviation. Both are footnotes, not blockers.

---

### 5. Time adjustment (quarterly) — VERDICT: REINFORCED for the holdout; this is what makes 1.04 the legitimate figure

**What the standard says.** Sales spanning multiple years are fine **provided prices are adjusted for market conditions** (§5.2). When the sales period is wide or sales predate the valuation date, "sale prices also should be adjusted to the assessment date to account for time trending" (§13.3.1 line 2266). "Time-adjusted sale price" is a defined term (Definitions p.118: "the price at which a property sold adjusted for the effects of price [changes over time]"). Using sales *after* the valuation date adjusted for time "helps ensure the independence of assessed values and sales prices" (§13.3.1) — i.e., it's an anti-sales-chasing measure.

**What we did.** Quarterly time adjustment in `data.process.time_adjustment`; the holdout ratio study divides predictions by **time-adjusted** sale price (`sale_price_time_adj`), giving median ratio ≈1.04.

**Read.** REINFORCED. Quarterly adjustment is a legitimate market-condition adjustment, and applying it makes the **holdout 1.04 the standards-compliant level figure** — it lands right in the IAAO 0.90–1.10 acceptable band (§11.1). The standard does not mandate a specific cadence; quarterly is defensible for a 2010–2025 window. One nuance: the standard cares that the adjustment be *empirically derived and documented* (it references the Standard on Verification and Adjustment of Sales). We should state the source/method of the quarterly index in the report narrative (§10.1.2 "summary of adjustments made to sales prices" line 1498). MISSED NUANCE (documentation only).

---

### 6. The "report ratio 2.95" (raw nominal price, wide window) — VERDICT: MORE FRAGILE; this is a real defect, not just a caveat

**What the standard says.** A ratio is "the appraised value divided by the sale price" where the sale price is a **market-value proxy as of the valuation date** — confirmed, screened, and **adjusted as necessary** (§3, §3.1, §4.2). Time adjustment to the valuation date is required when the window is wide (§5.2, §13.3.1). The numerator and denominator must describe value **as of the same date** (the report's own caveat even says this). Dividing a 2025-dated prediction by a 2010–2023 *nominal* price is comparing values at different dates — which the standard treats as invalid for a ratio study.

**What we did.** `ratio_study.py:466` sets `ground_truth = df_sales["sale_price"].values` — **raw nominal price**, not `sale_price_time_adj`. Over a 2010–2025 window with ~15 years of Oslo-area appreciation, this mechanically inflates the median ratio to **2.95**. Our build-summary correctly diagnoses this as a "measurement artifact, not model error." The published `ratio_study.md` shows 2.95 with a thoughtful caveat box about date alignment.

**Read.** This is the place where, under the standard, we are **MORE FRAGILE** — and we should stop treating it as merely a "caveat." Three problems:
1. **It's not a valid IAAO ratio.** The standard requires time adjustment for exactly this situation; an un-adjusted 35-year-spanning ratio is a category error, not a "different but legitimate frame." Calling it "the standard IAAO frame" in the report's caveat box (line 56) is **incorrect** — the IAAO frame *requires* time adjustment.
2. **The caveat is good but insufficient.** A reader who skims sees "median ratio 2.95" with an IAAO-standard header. Even with the caveat, presenting a number that is ~3× wrong because the denominator is mis-specified invites misreading.
3. **The scorecard JSON still carries `report_median_ratio: 2.95`** (even though the public site, to its credit, does *not* render it). It's a latent footgun.

**Fix (prioritised, this is the #1 analysis fix):**
- Change `ratio_study.py` (or our settings/wrapper) so the report frame divides by **`sale_price_time_adj`**, identical to the holdout. Then the "report" median collapses to ~1.0–1.1 and the report becomes a genuine IAAO study. This is a small, surgical change and removes the entire 2.95 problem at the source.
- If we cannot patch upstream cleanly, **relabel** the 2.95 explicitly as "median of *nominal* (un-time-adjusted) ratios over a 35-year window — NOT an IAAO-valid figure, shown only to illustrate cumulative price appreciation," and **remove the "standard IAAO frame" language** from the caveat box.
- Drop `report_median_ratio` from the public scorecard JSON, or rename it `nominal_ratio_illustrative` so it can never be mistaken for a compliance number.

---

### 7. Holdout / AVM evaluation & sales chasing — VERDICT: REINFORCED, and we're ahead of the curve on overfitting detection

**What the standard says.** The 2025 draft now explicitly addresses AVMs/independent models (§4.4.1, §13.5, Appendix A): when ratios are model-vs-value they're AMR not ASR, and must be labelled (§4.4.1 line 530). Model overfitting "can have the same practical effect of sales chasing" (Appendix B intro line 3082). The recommended overfitting/sales-chasing detector is a **second, structurally different model** (e.g., regression vs gradient boosting), ideally by a separate analyst, with independent data handling and random sample splits (Appendix B.5 lines 3204–3218). Split-sample (pre/post valuation-date) tests are recommended (Appendix B.3). CODs < 5 or >32% of ratios within ±2% of the median are red flags for sales chasing (Appendix B.4, Table 13).

**What we did.** 80/20 holdout (predictions scored on sales never trained on); MRA *and* LightGBM via Optuna, median-ensembled; the report has a dedicated **sales-chasing check** section (currently "Not evaluated — no `assr_market_value`"); the report caveat explicitly explains in-sample vs out-of-sample.

**Read.** REINFORCED, and arguably **ahead** of the typical jurisdiction:
- The 80/20 holdout is a legitimate generalisation test and is the right thing to headline. The standard doesn't *mandate* a holdout for a pure sales-ratio study (it's an applied-stats inference on sold parcels), but for an *AVM* it's the correct discipline and aligns with Appendix B.5's "random sample splits."
- Running **MRA + LightGBM** maps almost perfectly onto the draft's recommended two-structure overfitting check ("linear regression versus gradient boosting," Appendix B.5 line 3208). We currently use them as an *ensemble*; we could *also* use them as a **divergence diagnostic** (where MRA and LightGBM disagree sharply on unsold parcels = overfitting signal). Free win.
- Our COD≈49 makes sales-chasing/overfitting essentially impossible to *suspect* (the red flags are *low* COD < 5 and >32% concentration near the median — we are the opposite). So on the dimension the standard worries about most for AVMs, we are clean — and we should say so affirmatively: "COD is high, which rules out sales chasing / overfitting; our problem is dispersion, not over-tightness."
- **Labelling nuance (§4.4.1):** because we *are* the model, when we eventually compare our values against the official Asker assessment roll, those would be **AMR** (assessment-to-model) ratios if our model is the proxy, or ASR if sales are the proxy. We currently use sales as ground truth (ASR), which is the stronger/cleaner choice. Keep it, but be precise in language. MISSED NUANCE (minor, terminology).

**Fix.** Add an explicit "sales chasing ruled out by high COD" sentence (it's a genuine *strength* we're not claiming). Optionally add the MRA-vs-LightGBM divergence diagnostic.

---

### 8. Site / animation claims — VERDICT: mostly fine; two phrases to soften

**Claims on the public site (`index.html`, `viz.js`):**
1. "an **IAAO-standard** automated valuation model" (index.html:290, 309).
2. Scorecard kicker "**MASS APPRAISAL · LAND vs BUILDINGS**" and title "Valuation model"; summary JSON: "separating land from buildings (Asker, residential)... the basis for a land-value tax"; honest line: "the separate land model is the next step."
3. Scorecard stats: holdout median ratio 1.04; "~49 COD (IAAO target ≤ 15)" with warning; "15.3% within ±10% (industry aims > 50%)" with warning.
4. Animation figcaption: "a cluster of comparable homes and **the one outlier flagged for scrutiny**."

**Evaluation against the standard:**

- **"IAAO-standard" — MISSED NUANCE / slightly over-claimed.** We follow IAAO *methods* (median, COD, IQR trimming, bootstrap CIs, time adjustment, holdout) — that's real and defensible. But a fully "IAAO-standard ratio study" per §4.2.1 + §10.1.2 must report **level, uniformity, *and* vertical equity (price-related biases) with confidence intervals**, plus a representativeness narrative. We currently omit vertical equity from the public/report frame and don't compute VEI. So "IAAO-standard *methodology*" is fair; "IAAO-standard ratio study" is not yet literally true. Soften to "built to IAAO methodology" or fix point 3 first, then the claim becomes true.

- **"LAND vs BUILDINGS" / "separating land from buildings" — MORE FRAGILE vs the build facts (not the IAAO standard per se).** The build is a **single TOTAL-value model** (`run_vacant=False`, no land/vacant model ran; build-summary: "residential model group is now 6,759 improved / 0 vacant sales"). The scorecard's own honest line concedes "the separate land model is the **next** step." So the prominent kicker "LAND vs BUILDINGS" and the summary "separating a property's price into land value vs building value" describe an *aspiration*, not what the shipped model does. This isn't an IAAO issue — it's an internal-consistency / honesty issue, and it's the most over-stated claim on the site. **Fix:** change the kicker to "MASS APPRAISAL · TOTAL VALUE" and reword the summary to "an end-to-end IAAO-methodology AVM; splitting land from buildings is the planned next step." (The honest line already hints at this; make the headline match it.)

- **PE10 "within ±10% / industry aims > 50%" — MISSED NUANCE.** PE10 is an AVM-industry/EAA metric, **not** in the IAAO Ratio Studies standard. Sitting it under an "IAAO-standard" banner blends two different rulebooks. It's not *wrong* to show it (it's an honest accuracy signal and clearly labelled "industry," not "IAAO"), but for precision either (a) keep it but make sure the IAAO-specific metrics (median ratio, COD) are the ones labelled "IAAO," or (b) add the genuinely IAAO accuracy metric **MdAPE** (median absolute percentage error, §8.1.3) alongside it. The current copy already says "industry aims" (not "IAAO"), so this is minor — just don't let the IAAO banner imply PE10 is an IAAO metric.

- **Animation "the one outlier flagged for scrutiny" — REINFORCED / good.** This depicts the *sales-scrutiny* step (cluster/heuristic outlier flagging before modeling), which is precisely the §4.3 / Appendix C "identify → scrutinise → trim" workflow the standard demands. Showing scrutiny (not silent deletion) is exactly right. No change. The only caution: don't let viewers infer that flagging one comp-cluster outlier is the *whole* QC story — but a 3½-min explainer is allowed to simplify.

- **COD warning + honest line — REINFORCED.** "~49 (IAAO target ≤ 15)" with a warning marker, and "Right on average, not yet consistent per home" — this is *exactly* the honest level-vs-uniformity distinction the standard draws (§3.2: level and uniformity are the two components of accuracy). Keep it verbatim; it's the strongest honesty signal on the page.

---

## Consolidated fix list (prioritised)

**Analysis (openavmkit / report):**
1. **[HIGH] Fix the report frame to use `sale_price_time_adj`** (eliminates the bogus 2.95; makes `ratio_study.md` a valid IAAO study). — point 6
2. **[HIGH] Surface PRD + PRB (already computed) in `ratio_study.md`; implement VEI** (the 2025 draft's primary vertical-equity measure). — point 3
3. **[MED] Add a median-ratio confidence interval** to the report (level CI is a §4.2.1/§11.1.2 requirement). — point 1
4. **[MED] Add a representativeness + adjustments narrative** to the report (§10.1.1/§10.1.2): sample definition, why no quality/condition fields, source/method of the quarterly time index. — points 1, 5
5. **[LOW] Apply log transform before IQR trimming**, and document the symmetric-quantile fallback as a deviation. — point 4
6. **[LOW/FREE] Add an explicit "sales chasing / overfitting ruled out by high COD" statement**; optionally add the MRA-vs-LightGBM divergence diagnostic. — point 7

**Public framing (site / scorecard):**
7. **[HIGH] Change "LAND vs BUILDINGS" → "TOTAL VALUE"** and reword the JSON summary so the headline matches the shipped single-total-value model. — point 8
8. **[HIGH] Remove/rename `report_median_ratio: 2.95`** from `model_scorecard.json` (rename `nominal_ratio_illustrative` or delete). — point 6
9. **[MED] Soften "IAAO-standard ratio study" → "IAAO-methodology AVM"** until vertical equity is in the report; then the stronger claim becomes literally true. — point 8
10. **[MED] Add a one-line vertical-equity honesty note** ("lower-priced homes over-valued relative to higher-priced — consistent with the high COD"). — points 3, 8
11. **[LOW] Keep PE10 but ensure only median-ratio/COD carry the "IAAO" label**; consider adding MdAPE as the IAAO-native accuracy metric. — point 8

---

## Does our honest framing hold up overall?

**Yes, with a fixable asterisk.** The core honesty — "right on average (1.04), not consistent per home (COD ~49, far over target)" — is *exactly* the level-vs-uniformity story the 2025 standard tells, and we present it with warnings rather than spin. Our methods (median, IAAO COD formula, IQR ratio trimming within the 10% cap, bootstrap CIs, time adjustment, holdout) are genuinely standards-aligned, and on the one thing the draft most fears from an AVM — sales chasing / overfitting — our high COD affirmatively clears us.

The asterisk is that **two presented numbers are mis-framed under the standard** (the 2.95 nominal "IAAO" ratio, and the "LAND vs BUILDINGS" headline for a total-value model), and **one whole required dimension is missing publicly** (vertical equity / the new VEI, even though PRD/PRB are already computed and are out of tolerance). None of these is dishonest in intent — the build-notes diagnose the 2.95 correctly and the scorecard concedes the land model is "next" — but they are places where a careful IAAO reader could say "that figure doesn't mean what the label implies." Fix the report frame, publish the vertical-equity numbers, and retitle the land claim, and our work moves from "honestly-caveated" to "actually compliant."
