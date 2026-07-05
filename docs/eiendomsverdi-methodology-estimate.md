# Estimating Eiendomsverdi's AVM methodology

> An INFERENCE from their public product UI (evEstimat, the property "Nøkkelinfo" page, the
> "Sammenlignbare salg" table, the value history), their service descriptions, IAAO/EAA standards,
> and what we know about the Asker matrikkel fields + the Matrikkelen / Grunnboken data. Not insider
> knowledge — a defensible reconstruction, and a map of the gap between their inputs and ours.

## 1. What they sell (from the bank/finance page)
- **Avanserte statistiske verdivurderinger** — the AVM (`evEstimat`): a statistical market-value estimate.
- **Validering av fysiske verdivurderinger** — sanity-checking human/takst appraisals against the model.
- **Porteføljevask** — revaluing an entire mortgage portfolio at once (batch AVM).
- **Regulatoriske krav** — collateral/Basel-style reporting; **energi/klimarisiko** tools.
This is a bank-collateral AVM business: point value + confidence + comparables + an audit trail.

## 2. The model, reverse-engineered (evEstimat)
A **hybrid hedonic + comparable-sales AVM** (the standard for a residential AVM, and what the UI shows):
- A **statistical (hedonic/ML) value model** ("avanserte statistiske") trained on transactions, producing a point estimate.
- A **comparable-sales engine** ("Sammenlignbare salg" — 12 nearby recent comps with Dato/Pris/Totalverdi/M²-pris/P-ROM/Byggeår/ETG) for explainability and as a cross-check (exactly the comps+scrutiny workflow we animated).
- **Time handling**: "Estimer tilbake i tid" + a **Verdihistorikk** (markedssalg / e-takst / tinglyst) → time adjustment + a per-property price index, anchored to a `Verdi per [date]`.
- **Outputs**: point value, value type (Salgspris), value history, comps, and (per their EAA membership) an implied confidence/hit-rate.

## 3. Feature inventory — their inputs vs what we have for Asker
From the `evEstimat` dialog + Nøkkelinfo. **This table is the crux**: it shows the gap to close.

| Eiendomsverdi field | Norwegian | role | likely source | We have it (Asker)? |
|---|---|---|---|---|
| P-ROM (m²) | primærrom | headline living size | takst / FINN / Matrikkel | ⚠️ no (we have BRA, not P-ROM) |
| BRA (m²) | bruksareal | size | **Matrikkelen** | ✅ `bruksarealtilbolig` |
| BTA (m²) | bruttoareal | size | Matrikkelen | ✅ `bruttoareal*` (sparse) |
| Byggeår | year built | age | **Matrikkelen** | ❌ have `forstedato`; `byggeår` via full Matrikkel API |
| Etasje (x av N) | floor / total floors | level | Matrikkelen | ◑ total floors yes; unit's own floor no |
| Soverom | bedrooms | layout | FINN / takst | ❌ |
| Energimerke (A–G) | EPC | energy/quality proxy | **Enova** | ❌ (Enova register, semi-public) |
| Områdescore / Kommunescore (0–20) | location scores | location quality | **proprietary** | ❌ (proxy via OSM distances + Bygg_Asker risk percentiles) |
| Parkering / Heis / Balkong | amenities | value adj | takst / FINN / Matrikkel | ◑ `harheis` yes; rest no |
| Fellesgjeld / Andel f.gjeld | shared (condo) debt | price normalisation | borettslag reg / Grunnbok | ❌ |
| Eierform (Selveier / borettslag) | ownership form | segmentation | Matrikkel / Grunnbok | ◑ partial |
| Pris / Totalverdi / Dato | sale price + date | **target** | **Grunnboken/tinglysing** + FINN | ✅ `eiendomkjøpesum` / `…dato` |
| Prisantydning | asking price | market signal | **FINN** | ❌ |
| Oms.hastighet (days) | time on market | market signal | FINN | ❌ |
| Tvangssalgsrabatt | forced-sale discount | adjustment | Grunnbok (tvangssalg) | ✅ we see `eiendomomsetningstype` incl. Tvangssalg |
| Hjemmelshavere | owners | identity / validity | **Grunnboken** | ❌ (gated) |
| Comparable sales | sammenlignbare salg | method/cross-check | their sales DB | ✅ we built this for Asker |

## 4. Estimated data pipeline (the sources behind those fields)
- **Kartverket Matrikkelen** → building attributes: BRA/BTA, **byggeår**, type, floors, units, lot (via Teig), heis. (We use the open subset; they use the full API.)
- **Grunnboken / tinglysing** → the **price target** (kjøpesum), transaction type (Fritt salg / Tvangssalg), owners, the tinglyst value history. (Bulk-gated; they hold an agreement.)
- **FINN.no** → prisantydning (asking), **omsetningshastighet** (days on market), photos, rooms. (Eiendomsverdi powers Eiendom Norge's index from FINN + transactions.)
- **Enova** → energimerke (EPC).
- **Proprietary Områdescore/Kommunescore** → a 0–20 location-desirability score (their moat; likely built from amenities, transport, demographics, environmental risk — note Bygg_Asker already ships flood/landslide/radon/climate **percentiles**, a public analogue).
- **Geo/risk** (klima, skred, støy) → the same hazard layers we saw in `Bygg_Asker`.

## 5. Where this sits vs industry standards (IAAO / EAA)
- **Method**: hedonic + comps + time adjustment = textbook IAAO mass appraisal; the comps cross-check + sales validation = our scrutiny step.
- **Accuracy**: as an **EAA (European AVM Alliance) member**, their bar is the EAA Hit-Rate / PE10 / FSD accreditation (share within ±10 %, etc.) — the same `pe10` metric we report. Their edge over our run is **feature richness** (P-ROM, byggeår, energimerke, rooms, Områdescore, asking price, time-on-market), not exotic maths.
- **Honest read**: our Asker model uses ~5 of their ~15 signals. The missing ones are exactly the accuracy gap: **byggeår** (gettable from Matrikkel API), **rooms/asking/time-on-market** (FINN), **energimerke** (Enova), and the **Områdescore** (proprietary, but proxyable from OSM distances + the Bygg_Asker risk percentiles).

## 6. So what (for our project)
- To move our COD toward their band: add **byggeår** (cheap, Matrikkel), then **EPC + rooms**, then a home-grown **"area score"** from OSM distances + Bygg_Asker hazard percentiles (a public Områdescore analogue).
- Their product is a great **presentation template**: a per-property dashboard (Nøkkelinfo panel + value-over-time + comparable-sales table + map + a location score) is exactly what we could render from the Asker data to demonstrate we can build the same shape of product.

*All figures/fields above are read from public screenshots + public Norwegian data; treat Områdescore internals as unknown.*
