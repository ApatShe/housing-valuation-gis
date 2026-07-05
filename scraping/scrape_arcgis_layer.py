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

MAX_PAGE_SIZE = 2000
DEFAULT_PAGE_SIZE_FALLBACK = 1000
BETWEEN_PAGES_DELAY_SECONDS = 0.1


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Layer URL ending in /FeatureServer/<n> or /MapServer/<n>")
    parser.add_argument("--token", default=None, help="ArcGIS token (or set ARCGIS_TOKEN)")
    parser.add_argument("--where", default="1=1")
    parser.add_argument("--out", required=True, help="Output .parquet path")
    parser.add_argument("--csv", default=None, help="Optional .csv path (geometry dropped)")
    parser.add_argument("--page", type=int, default=0, help="Page size (0 = layer maxRecordCount, capped at 2000)")
    parser.add_argument("--out-fields", default="*")
    return parser


def get_json(session: requests.Session, url: str, params: dict) -> dict:
    response = session.get(url, params=params, timeout=120)
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and "error" in payload:
        raise SystemExit(f"ArcGIS error at {url}: {payload['error']}")
    return payload


def build_session(token: str | None) -> tuple[requests.Session, dict]:
    session = requests.Session()
    session.headers["User-Agent"] = "openavmkit-scraper"
    common_params = {"f": "json"}
    if token:
        common_params["token"] = token
    return session, common_params


def fetch_layer_metadata(session: requests.Session, layer_url: str, common_params: dict) -> dict:
    metadata = get_json(session, layer_url, common_params)
    supports_pagination = (metadata.get("advancedQueryCapabilities") or {}).get("supportsPagination", True)
    print(f"layer: {metadata.get('name')} | maxRecordCount={metadata.get('maxRecordCount')} | "
          f"pagination={supports_pagination} | geomType={metadata.get('geometryType')} | "
          f"fields={len(metadata.get('fields') or [])}")
    return metadata


def fetch_total_count(session: requests.Session, layer_url: str, common_params: dict, where: str) -> int | None:
    count_response = get_json(
        session, layer_url + "/query", {**common_params, "where": where, "returnCountOnly": "true"}
    )
    total = count_response.get("count")
    print(f"total matching where='{where}': {total}")
    return total


def fetch_all_features(
    session: requests.Session,
    layer_url: str,
    common_params: dict,
    where: str,
    out_fields: str,
    page_size: int,
    total: int | None,
):
    import geopandas as gpd

    pages = []
    fetched_count = 0
    while True:
        query_params = {
            **common_params,
            "where": where,
            "outFields": out_fields,
            "f": "geojson",
            "resultOffset": fetched_count,
            "resultRecordCount": page_size,
            "returnGeometry": "true",
        }
        geojson_response = get_json(session, layer_url + "/query", query_params)
        features = geojson_response.get("features", [])
        if not features:
            break
        pages.append(gpd.GeoDataFrame.from_features(features, crs="EPSG:4326"))
        fetched_count += len(features)
        print(f"  fetched {fetched_count}" + (f"/{total}" if total else ""))
        if total and fetched_count >= total:
            break
        exceeded_transfer_limit = (geojson_response.get("properties") or {}).get("exceededTransferLimit")
        if len(features) < page_size and not exceeded_transfer_limit:
            break
        time.sleep(BETWEEN_PAGES_DELAY_SECONDS)
    return pages


def write_outputs(gdf, out_path: str, csv_path: str | None) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    gdf.to_parquet(out_path)
    print("wrote", out_path)
    if csv_path:
        gdf.drop(columns="geometry").to_csv(csv_path, index=False)
        print("wrote", csv_path)


def main() -> None:
    args = build_arg_parser().parse_args()

    token = args.token or os.getenv("ARCGIS_TOKEN")
    layer_url = args.url.split("?")[0].rstrip("/")
    session, common_params = build_session(token)

    metadata = fetch_layer_metadata(session, layer_url, common_params)
    page_size = args.page or min(metadata.get("maxRecordCount") or DEFAULT_PAGE_SIZE_FALLBACK, MAX_PAGE_SIZE)
    total = fetch_total_count(session, layer_url, common_params, args.where)

    pages = fetch_all_features(
        session, layer_url, common_params, args.where, args.out_fields, page_size, total
    )
    if not pages:
        raise SystemExit("no features returned (check token / where clause)")

    import geopandas as gpd
    import pandas as pd

    gdf = gpd.GeoDataFrame(pd.concat(pages, ignore_index=True), geometry="geometry", crs="EPSG:4326")
    print(f"TOTAL rows: {len(gdf)} | columns: {len(gdf.columns)}")
    write_outputs(gdf, args.out, args.csv)


if __name__ == "__main__":
    main()
