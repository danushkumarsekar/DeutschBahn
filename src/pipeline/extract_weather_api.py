"""Source A Extractor: Open-Meteo Historical Weather JSON API (Free, No Key Required).

Fetches daily July 2025 weather (precipitation, rain, wind gusts, min/max temperature,
WMO weather codes) for every distinct German weather hub city defined in
`config/station_city_weather_lookup.csv`, lands raw nested JSON in Bronze (and S3),
and passes documents to the MongoDB document store.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from typing import Any

import requests

from src.pipeline.config import PipelineConfig
from src.pipeline.s3_storage import S3LakehouseSync

OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_FIELDS = (
    "weather_code,temperature_2m_max,temperature_2m_min,"
    "precipitation_sum,rain_sum,wind_speed_10m_max"
)


def _load_unique_weather_cities(cfg: PipelineConfig) -> list[dict[str, Any]]:
    cities: dict[str, dict[str, Any]] = {}
    with cfg.station_weather_lookup_csv.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            city = row["weather_city"].strip()
            if city not in cities:
                cities[city] = {
                    "weather_city": city,
                    "latitude": float(row["latitude"]),
                    "longitude": float(row["longitude"]),
                }
    return sorted(cities.values(), key=lambda c: c["weather_city"])


def extract_weather_json(cfg: PipelineConfig, use_cached_if_present: bool = True) -> dict[str, Any]:
    """Call Open-Meteo Archive API (1 batch call for all German hub cities) and save raw JSON."""
    print("\n=== SOURCE A: OPEN-METEO HISTORICAL WEATHER JSON API ===")
    raw_json_path = cfg.bronze_dir / "weather_raw.json"

    cities = _load_unique_weather_cities(cfg)
    ingested_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if use_cached_if_present and raw_json_path.exists() and raw_json_path.stat().st_size > 100:
        cached = json.loads(raw_json_path.read_text(encoding="utf-8"))
        print(
            f"  [Weather API] Using cached Bronze snapshot {raw_json_path.name} "
            f"({len(cached)} city documents)"
        )
        return {
            "source": "Open-Meteo Historical Archive API (cached bronze)",
            "raw_json_file": raw_json_path.name,
            "city_documents": len(cached),
            "total_city_days": sum(len(d.get("daily", {}).get("time", [])) for d in cached),
            "documents": cached,
        }

    params = {
        "latitude": ",".join(str(c["latitude"]) for c in cities),
        "longitude": ",".join(str(c["longitude"]) for c in cities),
        "start_date": cfg.weather_start_date,
        "end_date": cfg.weather_end_date,
        "daily": DAILY_FIELDS,
        "timezone": "Europe/Berlin",
    }

    resp = requests.get(OPEN_METEO_ARCHIVE_URL, params=params, timeout=30)
    resp.raise_for_status()
    payload = resp.json()
    if isinstance(payload, dict):
        payload = [payload]

    if len(payload) != len(cities):
        raise RuntimeError(
            f"Open-Meteo returned {len(payload)} locations, expected {len(cities)}."
        )

    documents: list[dict[str, Any]] = []
    for city_meta, raw_doc in zip(cities, payload):
        documents.append(
            {
                "_id": f"{city_meta['weather_city']}_{cfg.batch_month}",
                "weather_city": city_meta["weather_city"],
                "batch_month": cfg.batch_month,
                "requested_latitude": city_meta["latitude"],
                "requested_longitude": city_meta["longitude"],
                "api_latitude": raw_doc.get("latitude"),
                "api_longitude": raw_doc.get("longitude"),
                "elevation_m": raw_doc.get("elevation"),
                "timezone": raw_doc.get("timezone"),
                "daily_units": raw_doc.get("daily_units", {}),
                "daily": raw_doc.get("daily", {}),
                "_source_api": OPEN_METEO_ARCHIVE_URL,
                "_ingested_at_utc": ingested_at,
            }
        )

    raw_json_path.write_text(json.dumps(documents, indent=2), encoding="utf-8")
    total_days = sum(len(d.get("daily", {}).get("time", [])) for d in documents)
    print(
        f"  [Weather API] Fetched {len(documents)} nested city JSON docs "
        f"({total_days} city-days) -> {raw_json_path.name}"
    )

    if cfg.storage_mode == "s3":
        s3 = S3LakehouseSync(cfg)
        s3.sync_layer(cfg.bronze_dir, "bronze", suffixes=(".json",))

    return {
        "source": "Open-Meteo Historical Archive API",
        "raw_json_file": raw_json_path.name,
        "city_documents": len(documents),
        "total_city_days": total_days,
        "documents": documents,
    }
