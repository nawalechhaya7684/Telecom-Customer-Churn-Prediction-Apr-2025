# Model files

The backend loads `best_model.pt` and `model_meta.json` from this folder at startup.
`metrics.json` records the bundled model's test results.

To replace the model after training, copy `best_model.pt`, `model_meta.json`, and `metrics.json`
from the same training run into this folder. Restart the backend and check that
`GET /api/health` reports `"model_loaded": true`.
