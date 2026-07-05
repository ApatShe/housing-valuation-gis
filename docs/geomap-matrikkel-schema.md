# GeomapMatrikkel — building layer schema (from NTNU ArcGIS web map)

Source: NTNU ArcGIS Online web map `3f9044864f844f81902cccc107d1b0d3`
(`ntnu-gis.maps.arcgis.com`). This is a **building (bygning) layer joined to property transaction
(eiendomsomsetning) data** — i.e. it carries both parcel/building characteristics AND last-sale price,
which is exactly the universe+sales combo openavmkit needs. Likely the **Geodata AS "GeoMap"/Matrikkel**
product licensed to NTNU (commercial; access gated behind NTNU login — see scrape notes).

Example row transcribed from the popup screenshots (a garage/annex in Asker, gnr/bnr 336/608).
**Note:** the `,000000` suffixes and `21.10.1998, 12:00 a.m.` are ArcGIS *popup locale formatting* —
the raw REST API returns proper numeric doubles and epoch-millisecond dates (no comma parsing needed).

## Identifiers & cadastral keys
| Field | Example | Meaning / type |
|---|---|---|
| `OBJECTID` | 13688 | ArcGIS row id (OID) |
| `byggid` | 134419191 | Matrikkel building id (double) |
| `bygningsnr` | 194562322 | Official building number |
| `matrikkelenhetid` | 134296114 | Matrikkel **property** unit id (the join key to a sale) |
| `lopenr` | 0 | Running/sequence no. |
| `kommunenr` | 3025 | Municipality no. (Asker) |
| `kommunenavn` | Asker | Municipality name |
| `fylkeid` / `omradeid` | 30 / 3025 | County id / area id |
| `fylkesnavn` | Viken | County name |
| `gardsnr` (gnr) | 336 | Cadastral farm no. |
| `bruksnr` (bnr) | 608 | Cadastral holding no. |
| `festenr` | 0 | Lease no. |
| `seksjonsnr` | 0 | Section no. |
> Matrikkelnummer = `kommunenr-gardsnr/bruksnr[/festenr][/seksjonsnr]` → here `3025-336/608`.

## Building status / classification
| Field | Example | Meaning |
|---|---|---|
| `bygningstatuskode` / `bygningstatus` | TB / "Tatt i bruk" | Status code / label (in use) |
| `bygningstypekode` / `bygningstype` | 181 / "Garasje, uthus, anneks til bolig" | NS-3457 building type |
| `naringsgruppekode` / `naringsgruppe` | (empty) | Industry/use group |
| `opprinneskode` / `opprinnelse` | M / "Massivregistrering" | Data origin (mass registration) |
| `bygningsendringkode` / `bygningsendring` | (empty) | Change/event code |
| `verifisert` | 1 | Verified flag |
| `ufullstendigareal` | 1 | Incomplete-area flag |
| `harheis` | 0 | Has elevator |
| `vannforsyningskode`/`vannforsyning`, `avlopskode`/`avlop` | (empty) | Water supply / sewage |

## Areas (m²) — key valuation features
| Field | Example | Meaning |
|---|---|---|
| `bebygdareal` | 34 | Built-up (footprint) area |
| `bebygdarealkilde` | FkbBygningAreal | Source of footprint area |
| `fkbareal` | 34 | FKB-derived area |
| `bruksarealtilbolig` | 0 | Usable floor area, residential (BRA bolig) |
| `bruksarealtilannet` | 0 | Usable floor area, other |
| `bruksarealtotalt` | 0 | Usable floor area, total |
| `bruttoarealtilbolig` / `bruttoarealtilannet` / `bruttoarealtotalt` | 0 | Gross area (BTA) residential/other/total |
| `alternativtareal` / `alternativtareal2` | 0 | Alternative area measures |
| `utenbebygdareal` | 0 | Unbuilt area |

## Structure / counts
| Field | Example | Meaning |
|---|---|---|
| `antallboenheter` | 0 | No. of dwelling units |
| `antalletasjer` | 0 | Total floors |
| `antallhovedetasjer` / `antallkjelleretasjer` / `antallloft` / `antallunderetasjer` | 0 | Main / basement / loft / sub floors |
| `antallreg` / `antallferdig` | 1 / 1 | No. registered / completed |
| `forstedato` / `sistedato` | (empty) | First / last date |

## Heritage / misc flags
| Field | Example | Meaning |
|---|---|---|
| `harsefrakminne` | 0 | Has SEFRAK (pre-1900 heritage) registration |
| `harkulturminne` | 0 | Has cultural-heritage registration |
| `p25statuskode` / `p25status` | (empty) | (process/quality status) |

## ★ Transactions — the AVM target (per matrikkelenhet)
| Field | Example | Meaning |
|---|---|---|
| `eiendomkjopesum` | 560000 | **Sale price (NOK)** of the property |
| `eiendomomsetningsdato` | 1998-10-21 | **Sale date** |
| `eiendomomsetningstypekode` / `eiendomomsetningstype` | 1 / "Fritt salg" | Transaction type — **"Fritt salg" = arms-length free-market sale** (filter on this for AVM) |
| `sistefrittsalgdato` | 1998-10-21 | Date of the **last free-market sale** |
| `sistefrittsalgeiendomkjopesum` | 560000 | Price of the last free-market sale |
| `eiendomomsetningavbygning` | (empty) | Whether transaction was of building |
| `antall_matrikkelenhet` / `antall_festegrunn` / `antall_seksjon` | 1 / 0 / 0 | # property units / leases / sections in the transaction |
| `omsatte_matrikkelenhet` | 134296114 | The matrikkelenhet(er) transacted (join key) |
| `omsatte_festegrunn` / `omsatte_seksjon` | (empty) | Transacted leases / sections |

## Mapping to openavmkit
- **Universe** ← all rows (building geometry + areas + type + counts + cadastral keys).
- **Sales** ← rows where `eiendomomsetningstype == "Fritt salg"` (arms-length), using
  `eiendomkjopesum` as the price target and `eiendomomsetningsdato` as the sale date.
- **Join/keys** ← `matrikkelnummer` (kommunenr-gnr/bnr) + `matrikkelenhetid`; geometry gives the spatial layer.
- **Caveats:** price is at the **matrikkelenhet (property)** level, attributed to each building — multiple
  buildings on one property share the sale; many rows will have old/no sales (1998 here);
  `bruksareal*` is 0 for this garage but populated for dwellings. De-duplicate to one sale per property
  before modeling, and restrict to recent, arms-length sales.
