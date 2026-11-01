# Model files

Copy these two files from `MyDrive/waste-classification/outputs/` (produced by `ml/train_colab.ipynb`) into this folder:

- `best_model.pt`
- `model_meta.json`

Then restart the backend. `GET /api/health` should report `"model_loaded": true`.
