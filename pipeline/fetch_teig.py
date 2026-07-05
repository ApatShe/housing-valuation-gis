"""Fetch real cadastral lot area for Asker from Geonorge's open WFS.

Source: Matrikkelen - Eiendomskart Teig (Kartverket / Geonorge), CC BY 4.0, no token.
  WFS endpoint: https://wfs.geonorge.no/skwms1/wfs.matrikkelen-eiendomskart-teig
  Feature type: app:Teig  (lot polygons, "teiger")
  Native CRS:   EPSG:25833 (ETRS89 / UTM33N, metres)

A *teig* is one contiguous parcel polygon. It is linked to one or more
*matrikkelenheter* (legal property units, gnr/bnr[/festenr]); a property can also
span several teiger. So teig <-> matrikkelenhet is many-to-many. We:

  * paginate GetFeature with count + startIndex over the Asker bbox (the one-shot
    fetch of all ~65k teiger 504-timed-out previously; paged at count=1000 each
    request is small and is persisted incrementally to a raw cache);
  * for each teig parse the polygon, its pre-computed area `lagretBeregnetAreal`
    (m^2, authoritative), and every distinct matrikkelnummer (gardsnummer,
    bruksnummer, festenummer) it touches — sections (`Seksjon`) of a building all
    share the building's physical teig, so we collapse to (gnr,bnr,festenr) and
    ignore seksjonsnummer;
  * attribute teig area to each matrikkelnummer it lists. A teig shared by N
    distinct matrikkelnummer (`teigMedFlereMatrikkelenheter=true`) is split
    *equally* (area / N) and flagged, since the cadastre does not record per-unit
    shares; an unshared teig gives its full area;
  * SUM attributed area per matrikkelnummer (a property spanning several teiger).

Kommune-number note: our building source uses the *old* Asker number 3025 (and a
couple of 3024 Baerum strays); the live WFS uses the *new* 3203 (post-2024 reform).
gnr/bnr are stable within Asker, so we join on (gnr,bnr,festenr) and ignore the
kommune prefix entirely. The bbox is Asker-only, so cross-kommune gnr/bnr
collisions are not a concern here.

Outputs (next to this script):
  teig_raw/page_*.xml          raw GML pages (resume cache; safe to delete)
  teig_lot_area.parquet        one row per (gardsnr, bruksnr, festenr):
                               lot_area_sqm, n_teiger, any_shared_teig

Run with the repo venv:
    .venv/bin/python notebooks/pipeline/data/no-asker/fetch_teig.py
"""

import math
import os
import time
import xml.etree.ElementTree as ET

import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(HERE, "teig_raw")
OUT_PARQUET = os.path.join(HERE, "teig_lot_area.parquet")

WFS_URL = "https://wfs.geonorge.no/skwms1/wfs.matrikkelen-eiendomskart-teig"
TYPE_NAME = "app:Teig"
SRS = "urn:ogc:def:crs:EPSG::25833"

# Asker extent in EPSG:25833 (from the building points' bounds, padded).
BBOX = (236000.0, 6606000.0, 253000.0, 6648000.0)

PAGE_SIZE = 1000  # features per GetFeature request
REQUEST_TIMEOUT = 240  # seconds
MAX_RETRIES = 4
RETRY_BACKOFF = 5  # seconds, multiplied by attempt number

NS = {
    "wfs": "http://www.opengis.net/wfs/2.0",
    "gml": "http://www.opengis.net/gml/3.2",
    "app": "http://skjema.geonorge.no/SOSI/produktspesifikasjon/"
    "Matrikkelen-Eiendomskart-Teig/20211101",
}


def _bbox_param() -> str:
    return f"{BBOX[0]},{BBOX[1]},{BBOX[2]},{BBOX[3]},{SRS}"


def get_total_count() -> int:
    """resultType=hits — fast server-side count of teiger in the bbox."""
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": TYPE_NAME,
        "resultType": "hits",
        "srsName": SRS,
        "bbox": _bbox_param(),
    }
    r = requests.get(WFS_URL, params=params, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    return int(root.attrib.get("numberMatched", "0"))


def fetch_page(start_index: int, count: int) -> bytes:
    """One paged GetFeature, with retry/backoff. Returns raw GML bytes."""
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": TYPE_NAME,
        "srsName": SRS,
        "count": str(count),
        "startIndex": str(start_index),
        "bbox": _bbox_param(),
    }
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(WFS_URL, params=params, timeout=REQUEST_TIMEOUT)
            if r.status_code == 200 and b"<app:Teig " in r.content:
                return r.content
            if r.status_code == 200 and b"numberReturned=\"0\"" in r.content:
                return r.content  # legit empty tail page
            last_err = f"HTTP {r.status_code}, len {len(r.content)}"
        except requests.RequestException as exc:  # timeouts, conn resets, 504s
            last_err = repr(exc)
        wait = RETRY_BACKOFF * attempt
        print(f"    retry {attempt}/{MAX_RETRIES} (start={start_index}): "
              f"{last_err}; sleeping {wait}s")
        time.sleep(wait)
    raise RuntimeError(f"page start={start_index} failed after "
                       f"{MAX_RETRIES} tries: {last_err}")


def download_all() -> int:
    """Paginate the whole bbox into RAW_DIR/page_*.xml. Resumable. Returns page count."""
    os.makedirs(RAW_DIR, exist_ok=True)
    total = get_total_count()
    n_pages = math.ceil(total / PAGE_SIZE)
    print(f"Total teiger in Asker bbox: {total} -> {n_pages} pages of {PAGE_SIZE}")
    for page in range(n_pages):
        start = page * PAGE_SIZE
        path = os.path.join(RAW_DIR, f"page_{page:04d}.xml")
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue  # already downloaded (resume)
        t0 = time.time()
        data = fetch_page(start, PAGE_SIZE)
        with open(path, "wb") as fh:
            fh.write(data)
        n_here = data.count(b"<app:Teig ")
        print(f"  page {page + 1}/{n_pages} start={start} -> "
              f"{n_here} teiger, {len(data) / 1e6:.1f} MB, {time.time() - t0:.1f}s",
              flush=True)
    return n_pages


def _poslist_to_rings(elem) -> list:
    """Extract exterior+interior rings (lists of (x, y)) from a gml:Polygon/Surface."""
    rings = []
    # Polygons live under <gml:Polygon> exterior/interior LinearRing posList,
    # or under <gml:Surface>/<gml:patches>/<gml:PolygonPatch>. Handle both by just
    # walking every LinearRing and recording whether it is exterior or interior.
    for ring_parent_tag in ("exterior", "interior"):
        for ring in elem.iter(f"{{{NS['gml']}}}{ring_parent_tag}"):
            poslist = ring.find(f".//{{{NS['gml']}}}posList")
            if poslist is None or not poslist.text:
                continue
            nums = [float(v) for v in poslist.text.split()]
            coords = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
            rings.append((ring_parent_tag, coords))
    return rings


def parse_pages():
    """Parse all RAW_DIR pages into per-teig records.

    Returns list of dicts: {teig_id, area_sqm, shared, matrikkel: [(gnr,bnr,fnr), ...]}.
    """
    from shapely.geometry import Polygon

    records = []
    seen_teig = set()
    files = sorted(f for f in os.listdir(RAW_DIR) if f.endswith(".xml"))
    for fname in files:
        path = os.path.join(RAW_DIR, fname)
        tree = ET.parse(path)
        root = tree.getroot()
        for teig in root.iter(f"{{{NS['app']}}}Teig"):
            teig_gml_id = teig.attrib.get(f"{{{NS['gml']}}}id", "")
            teig_id = teig_gml_id.replace("teig.", "")
            if teig_id in seen_teig:  # paging is stable, but guard against dupes
                continue
            seen_teig.add(teig_id)

            # --- area: prefer pre-computed lagretBeregnetAreal, fall back to polygon ---
            area_node = teig.find(
                f"{{{NS['app']}}}teigareal/{{{NS['app']}}}Areal/"
                f"{{{NS['app']}}}lagretBeregnetAreal"
            )
            area_sqm = None
            if area_node is not None and area_node.text:
                try:
                    area_sqm = float(area_node.text)
                except ValueError:
                    area_sqm = None
            if area_sqm is None:
                # fall back to summing polygon area (exterior - interior) in 25833
                omrade = teig.find(f"{{{NS['app']}}}område")
                poly_area = 0.0
                if omrade is not None:
                    rings = _poslist_to_rings(omrade)
                    exterior_rings = [coords for kind, coords in rings if kind == "exterior"]
                    interior_rings = [coords for kind, coords in rings if kind == "interior"]
                    for exterior in exterior_rings:
                        if len(exterior) >= 4:
                            poly = Polygon(exterior, interior_rings if len(exterior_rings) == 1 else [])
                            poly_area += abs(poly.area)
                area_sqm = poly_area if poly_area > 0 else None

            shared_node = teig.find(f"{{{NS['app']}}}teigMedFlereMatrikkelenheter")
            shared = (shared_node is not None and shared_node.text == "true")

            # --- distinct matrikkelnummer (gnr, bnr, festenr); ignore seksjon ---
            matrikkel_numbers = set()
            for matrikkelenhet in teig.iter(f"{{{NS['app']}}}Matrikkelenhet"):
                gardsnr_node = matrikkelenhet.find(f"{{{NS['app']}}}gardsnummer")
                bruksnr_node = matrikkelenhet.find(f"{{{NS['app']}}}bruksnummer")
                festenr_node = matrikkelenhet.find(f"{{{NS['app']}}}festenummer")
                if gardsnr_node is None or bruksnr_node is None or gardsnr_node.text is None or bruksnr_node.text is None:
                    continue
                gnr = int(gardsnr_node.text)
                bnr = int(bruksnr_node.text)
                fnr = int(festenr_node.text) if (festenr_node is not None and festenr_node.text) else 0
                matrikkel_numbers.add((gnr, bnr, fnr))

            records.append(
                {
                    "teig_id": teig_id,
                    "area_sqm": area_sqm,
                    "shared": shared,
                    "matrikkel": sorted(matrikkel_numbers),
                }
            )
    return records


def aggregate(records) -> pd.DataFrame:
    """Attribute teig area to each matrikkelnummer, then SUM per matrikkelnummer.

    Shared teiger (>1 distinct matrikkelnummer) split area equally and set a flag.
    """
    rows = []
    for record in records:
        matrikkel_numbers = record["matrikkel"]
        area = record["area_sqm"]
        if area is None or not matrikkel_numbers:
            continue
        owner_count = len(matrikkel_numbers)
        share = area / owner_count
        is_shared = record["shared"] or owner_count > 1
        for (gnr, bnr, fnr) in matrikkel_numbers:
            rows.append(
                {
                    "gardsnr": gnr,
                    "bruksnr": bnr,
                    "festenr": fnr,
                    "teig_area_attrib": share,
                    "teig_id": record["teig_id"],
                    "shared_teig": is_shared,
                }
            )
    long = pd.DataFrame(rows)
    if long.empty:
        return pd.DataFrame(
            columns=["gardsnr", "bruksnr", "festenr", "lot_area_sqm",
                     "n_teiger", "any_shared_teig"]
        )

    agg = (
        long.groupby(["gardsnr", "bruksnr", "festenr"], as_index=False)
        .agg(
            lot_area_sqm=("teig_area_attrib", "sum"),
            n_teiger=("teig_id", "nunique"),
            any_shared_teig=("shared_teig", "max"),
        )
    )
    agg["lot_area_sqm"] = agg["lot_area_sqm"].round(1)
    return agg


def main() -> None:
    download_all()
    print("Parsing pages ...", flush=True)
    records = parse_pages()
    print(f"Parsed {len(records)} unique teiger")
    n_with_area = sum(1 for r in records if r["area_sqm"] is not None)
    n_shared = sum(1 for r in records if r["shared"])
    print(f"  with area: {n_with_area}; shared (teigMedFlereMatrikkelenheter): {n_shared}")

    agg = aggregate(records)
    agg.to_parquet(OUT_PARQUET, index=False)
    print(f"Wrote {len(agg)} matrikkelnummer lot areas to {OUT_PARQUET}")
    print(f"  median lot_area_sqm: {agg['lot_area_sqm'].median():.0f}")
    print(f"  matrikkelnummer touching a shared teig: "
          f"{int(agg['any_shared_teig'].sum())}")
    print(f"  matrikkelnummer spanning >1 teig: {int((agg['n_teiger'] > 1).sum())}")


if __name__ == "__main__":
    main()
