# Synthetic testing data only

`synthetic_sensor_feature_test_data.csv` contains generated feature rows for
local development and automated testing. Every row has
`data_origin=synthetic_test_only` and a non-real test site identifier.

It contains four test scenarios:

- `NORMAL`
- `DISTURBANCE`
- `SENSOR_FAULT`
- `HIGH_RISK_SIMULATED`

Use this file to test the feature-to-model path, class handling, train/validation/test
splits, and quality-gate behavior. In particular, rows labelled `SENSOR_FAULT`
have `quality_status=DEGRADED` and `expected_pre_inference_action=REJECT_QUALITY`.

Do not combine this data with NOAA or real device records. Do not use it to claim
prediction accuracy or to control alerts or sirens.
