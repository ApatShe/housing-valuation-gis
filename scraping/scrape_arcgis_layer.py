#!/usr/bin/env python3
"""Scrape an ArcGIS FeatureServer/MapServer layer to GeoParquet (+ optional CSV).

Built for the NTNU "GeomapMatrikkel" building+transaction layer (org-gated — needs an NTNU
ArcGIS token), but works for any paginated ArcGIS REST layer.

How to get URL + token from the logged-in Map Viewer:
  1. Open the web map while signed in to NTNU ArcGIS.
  2. DevTools (F12) -> Network tab -> click a building / pan to trigger a feature query.
  3. Find the request whose path ends in `/query` (under a .../FeatureServer/<n> or /MapServer/<n>).
  4. Copy the service-layer URL (everything up to and including /<n>) and the `token=...` value.

Run with the openavmkit venv (it already has requests + geopandas + pyarrow):
  /home/apatshe/personal/housing/openavmkitPatrick/.venv/bin/python \
    /home/apatshe/personal/housing/notes/scrape_arcgis_layer.py \
      --url "https://<host>/.../FeatureServer/0" \
      --token "PASTE_TOKEN" \
      --out  /home/apatshe/personal/housing/data/geomap_matrikkel.parquet --csv /home/apatshe/personal/housing/data/geomap_matrikkel.csv

Tip: only arms-length sales for AVM ->  --where "eiendomomsetningstype='Fritt salg'"
"""
import argparse
import os
import time

import requests


def get_json(session, url, params):
    r = session.get(url, params=params, timeout=120)
    r.raise_for_status()
    d = r.json()
    if isinstance(d, dict) and "error" in d:
        raise SystemExit(f"ArcGIS error at {url}: {d['error']}")
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True, help="Layer URL ending in /FeatureServer/<n> or /MapServer/<n>")
    ap.add_argument("--token", default=None, help="ArcGIS token (or set ARCGIS_TOKEN)")
    ap.add_argument("--where", default="1=1")
    ap.add_argument("--out", required=True, help="Output .parquet path")
    ap.add_argument("--csv", default=None, help="Optional .csv path (geometry dropped)")
    ap.add_argument("--page", type=int, default=0, help="Page size (0 = layer maxRecordCount, capped at 2000)")
    ap.add_argument("--out-fields", default="*")
    args = ap.parse_args()

    token = args.token or os.getenv("ARCGIS_TOKEN")
    url = args.url.split("?")[0].rstrip("/")

    s = requests.Session()
    s.headers["User-Agent"] = "openavmkit-scraper"
    common = {"f": "json"}
    if token:
        common["token"] = token

    meta = get_json(s, url, common)
    maxrc = meta.get("maxRecordCount") or 1000
    supports_pag = (meta.get("advancedQueryCapabilities") or {}).get("supportsPagination", True)
    print(f"layer: {meta.get('name')} | maxRecordCount={maxrc} | pagination={supports_pag} "
          f"| geomType={meta.get('geometryType')} | fields={len(meta.get('fields') or [])}")
    page = args.page or min(maxrc, 2000)

    cnt = get_json(s, url + "/query", {**common, "where": args.where, "returnCountOnly": "true"})
    total = cnt.get("count")
    print(f"total matching where='{args.where}': {total}")

    import geopandas as gpd
    import pandas as pd

    frames = []
    offset = 0
    while True:
        q = {**common, "where": args.where, "outFields": args.out_fields, "f": "geojson",
             "resultOffset": offset, "resultRecordCount": page, "returnGeometry": "true"}
        gj = get_json(s, url + "/query", q)
        feats = gj.get("features", [])
        if not feats:
            break
        frames.append(gpd.GeoDataFrame.from_features(feats, crs="EPSG:4326"))
        offset += len(feats)
        print(f"  fetched {offset}" + (f"/{total}" if total else ""))
        if total and offset >= total:
            break
        if len(feats) < page and not (gj.get("properties") or {}).get("exceededTransferLimit"):
            break
        time.sleep(0.1)

    if not frames:
        raise SystemExit("no features returned (check token / where clause)")
    gdf = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), geometry="geometry", crs="EPSG:4326")
    print(f"TOTAL rows: {len(gdf)} | columns: {len(gdf.columns)}")

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    gdf.to_parquet(args.out)
    print("wrote", args.out)
    if args.csv:
        gdf.drop(columns="geometry").to_csv(args.csv, index=False)
        print("wrote", args.csv)


if __name__ == "__main__":
    main()
