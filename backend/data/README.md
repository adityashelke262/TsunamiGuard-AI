# TsunamiGuard data

## `noaa_historical_tsunami_events.csv`

This file is a direct extract of NOAA's Global Historical Tsunami Event Catalog.
It contains 2,616 real historical source-event records, including the original
event date fields, source coordinates, primary magnitude, focal depth, maximum
water height, cause code, impact fields, and event validity. `source_longitude`
and `source_latitude` repeat the source geometry returned by NOAA's map service.

Use it for:

- identifying and labelling historical tsunami events;
- selecting real cases for offline scenario evaluation;
- adding earthquake/event context after matching by time and location.

Do not use it by itself to train the current `ProcessedFeature` Decision Tree.
It does not contain measurements from this project's MS5837 pressure sensor,
ADXL355 accelerometer, or local water-level sensor. Creating those feature
columns from unrelated sources would fabricate sensor records.

Source: NOAA NCEI / NGDC-WDS Global Historical Tsunami Database, served through
the ArcGIS feature layer recorded in `noaa_historical_tsunami_events.metadata.json`.
The downloader in `backend/scripts/download_noaa_tsunami_catalog.py` can refresh
the extract while preserving the source schema.
