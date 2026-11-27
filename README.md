# Waste Classification System

An image-based waste classification system for sorting stations. A convolutional neural network
(EfficientNetV2-S, fine-tuned with transfer learning) identifies the material of an item and the
web console assigns it to a material stream, flags low-confidence results for manual review and
keeps an audit log of every classification.

The repository includes a trained model in `backend/models/`. Start with
[Run the backend](#run-the-backend) to use it.

**Classes** (from the [TrashNet](https://github.com/garythung/trashnet) dataset):

| Class | Stream code | Target stream |
|---|---|---|
| Cardboard | OCC | Fibre line · Corrugated cardboard |
| Glass | GLS | Glass cullet |
| Metal | MET | Metals · Ferrous / non-ferrous |
| Paper | MXP | Fibre line · Mixed paper |
| Plastic | PLA | Plastics · Rigid containers |
| Residual (`trash`) | RES | Residual · Landfill / RDF |

## Features

- **Inspection** – upload, drop or paste an image to get the detected material, confidence,
  an *Accepted* / *Review* status, the target stream and handling instructions.
- **Records** – all classified items, filterable by class and status, with a detail view and CSV export.
- **Analytics** – totals, items per material, review rate and model information.

## Tech stack

| Part | Stack |
|---|---|
| Model training | PyTorch, torchvision (EfficientNetV2-S, ImageNet weights) |
| Backend | Python, FastAPI, SQLite (SQLAlchemy) |
| Frontend | React + Vite (JavaScript) |

## Project structure

```
Waste-Classification/
├── ml/
│   ├── train_colab.ipynb    # training on Google Colab
│   ├── train.py             # training on your own machine
│   └── requirements.txt
├── backend/
│   ├── app/                 # FastAPI app (routes, model loading, database, schemas)
│   ├── models/              # trained weights, metadata, and test metrics
│   ├── tests/
│   └── requirements.txt
└── frontend/                # React + Vite web app
```

---

## Train or replace the model

Both options run the same pipeline and produce the same two files the backend needs:
**`best_model.pt`** (weights) and **`model_meta.json`** (class names, input size, normalization,
test accuracy). Reports (`metrics.json`, `confusion_matrix.png`, `training_curves.png`, `history.csv`)
are saved next to them.

Training uses a stratified 70 / 15 / 15 train/validation/test split and two phases:
the new classifier head is trained first with the backbone frozen, then the whole network is
fine-tuned with early stopping.

### Option A – Google Colab (no local GPU needed)

1. Open `ml/train_colab.ipynb` in [Google Colab](https://colab.research.google.com) (*File → Upload notebook*).
2. Select *Runtime → Change runtime type → T4 GPU*.
3. Run the cells from top to bottom. The notebook mounts Google Drive, downloads TrashNet to
   `MyDrive/waste-classification/data/` (only once) and writes the results to
   `MyDrive/waste-classification/outputs/`. Expect roughly 15–25 minutes on a T4.
4. Download `best_model.pt`, `model_meta.json`, and `metrics.json` from Drive or the last notebook
   cell. Copy them into `backend/models/`.

### Option B – Train locally

Recommended hardware: an NVIDIA GPU with CUDA, or an Apple Silicon Mac (uses the MPS backend
automatically). Training on CPU works but can take several hours.

```bash
cd ml
python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # for CUDA, install the matching torch build from pytorch.org first
python train.py --copy-to-backend
```

The script downloads TrashNet into `ml/data/` and writes the results to `ml/outputs/`.
With `--copy-to-backend`, it copies the weights and metadata into `backend/models/`.
Copy `ml/outputs/metrics.json` into `backend/models/` to update the test report.

Useful options (`python train.py --help` for all):

| Option | Default | Purpose |
|---|---|---|
| `--batch-size` | 32 | Use 16 or 8 if you run out of GPU memory |
| `--head-epochs` / `--ft-epochs` | 5 / 20 | Epochs for each training phase |
| `--img-size` | 384 | Input resolution (lower is faster, usually less accurate) |
| `--device` | auto | `cuda`, `mps` or `cpu` |
| `--num-workers` | 4 | Data loading processes |
| `--subset N` | – | Train on N images only, for a quick check that everything runs |

---

## Run the backend

Requires Python 3.10–3.12 (3.11 recommended).

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- Interactive API docs: http://localhost:8000/docs
- The SQLite database (`waste.db`) and stored images (`uploads/`) are created automatically.
- If the model files are missing, the server still starts and reports the problem at `/api/health`.

Run the tests (they use randomly initialised weights, so no trained model is required):

```bash
pytest
```

### API

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Server and model status, classes, stream definitions |
| POST | `/api/predict` | Multipart `file` upload → class, confidence, top-3, review flag, stream, inference time |
| GET | `/api/history?limit=&offset=&label=&status=` | Classification records, newest first (`status` = `accepted` or `review`) |
| GET | `/api/history/export?label=&status=` | Records as CSV |
| GET | `/api/history/{id}` | Single record |
| DELETE | `/api/history/{id}` | Delete a record and its image |
| DELETE | `/api/history` | Delete all records |
| GET | `/api/stats` | Totals, per-class counts, recovery and review counts, confidence histogram |

## Run the frontend

Requires Node.js 18 or newer.

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. During development, Vite forwards `/api` and `/uploads` to the
backend on port 8000. For a production build run `npm run build` and serve `frontend/dist/`.

---

## Configuration

Backend environment variables (all optional):

| Variable | Default | Description |
|---|---|---|
| `MODEL_DIR` | `backend/models` | Folder with `best_model.pt` and `model_meta.json` |
| `UPLOAD_DIR` | `backend/uploads` | Where classified images are stored |
| `DATABASE_URL` | `sqlite:///backend/waste.db` | SQLAlchemy database URL |
| `REVIEW_THRESHOLD` | `0.6` | Results below this confidence are flagged for manual review |
| `DEVICE` | `auto` | `auto` (cuda → mps → cpu), `cuda`, `mps` or `cpu` |
| `MAX_UPLOAD_MB` | `10` | Maximum image size |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |

Frontend environment variables (put them in `frontend/.env`):

| Variable | Default | Description |
|---|---|---|
| `VITE_API_URL` | *(empty)* | Backend URL if not using the dev proxy, e.g. `http://localhost:8000` |

## Dataset

TrashNet by Gary Thung and Mindy Yang – 2,527 images in six classes
(cardboard, glass, metal, paper, plastic, trash). See the
[TrashNet repository](https://github.com/garythung/trashnet) for license and citation details.
