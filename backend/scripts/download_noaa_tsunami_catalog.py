"""Download NOAA's historical tsunami-event catalog without altering its measurements.

The output is an event catalog for event labels and contextual features. It is not
an ESP32 training set: NOAA does not supply collocated ADXL355, MS5837, or local
water-level readings for every event.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


LAYER_URL = (
    "https://services.arcgis.com/jIL9msH9OI208GCb/ArcGIS/rest/services/"
    "Historical_Tsunami_Events/FeatureServer/0"
)
PAGE_SIZE = 1_000
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "data"
CSV_PATH = OUTPUT_DIR / "noaa_historical_tsunami_events.csv"
METADATA_PATH = OUTPUT_DIR / "noaa_historical_tsunami_events.metadata.json"


def fetch_json(url: str, parameters: dict[str, object]) -> dict:
    query = urlencode({**parameters, "f": "json"})
    with urlopen(f"{url}?{query}", timeout=60) as response:
        payload = json.load(response)
    if "error" in payload:
        raise RuntimeError(payload["error"])
    return payload


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    layer = fetch_json(LAYER_URL, {})
    source_fields = [field["name"] for field in layer["fields"]]
    records: list[dict[str, object]] = []
    offset = 0

    while True:
        page = fetch_json(
            f"{LAYER_URL}/query",
            {
                "where": "1=1",
                "outFields": "*",
                "returnGeometry": "true",
                "resultOffset": offset,
                "resultRecordCount": PAGE_SIZE,
                "orderByFields": "OBJECTID ASC",
            },
        )
        features = page.get("features", [])
        if not features:
            break

        for feature in features:
            row = dict(feature.get("attributes", {}))
            geometry = feature.get("geometry") or {}
            row["source_longitude"] = geometry.get("x")
            row["source_latitude"] = geometry.get("y")
            records.append(row)

        offset += len(features)
        if len(features) < PAGE_SIZE and not page.get("exceededTransferLimit"):
            break

    extracted_at = datetime.now(timezone.utc).isoformat()
    fieldnames = source_fields + ["source_longitude", "source_latitude"]

    with CSV_PATH.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)

    metadata = {
        "dataset_name": "NOAA Global Historical Tsunami Event Catalog",
        "purpose": "Event labels and contextual features only; not a direct ESP32 sensor training dataset.",
        "source_layer": LAYER_URL,
        "source_organization": "NOAA National Centers for Environmental Information / NGDC-WDS",
        "retrieved_at_utc": extracted_at,
        "record_count": len(records),
        "original_field_names": source_fields,
        "added_fields": ["source_longitude", "source_latitude"],
        "license_and_citation": layer.get("copyrightText"),
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Wrote {len(records)} source records to {CSV_PATH}")


if __name__ == "__main__":
    main()
