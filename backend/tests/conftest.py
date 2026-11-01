"""Test setup: a temporary model dir with random (untrained) weights, uploads dir and SQLite DB."""
import json
import os
import tempfile
from pathlib import Path

import pytest
import torch
from torchvision.models import efficientnet_v2_s

CLASSES = ["cardboard", "glass", "metal", "paper", "plastic", "trash"]

_tmp = Path(tempfile.mkdtemp(prefix="waste-test-"))
model_dir = _tmp / "models"
model_dir.mkdir()
torch.save(efficientnet_v2_s(num_classes=len(CLASSES)).state_dict(), model_dir / "best_model.pt")
(model_dir / "model_meta.json").write_text(json.dumps({
    "architecture": "efficientnet_v2_s",
    "num_classes": len(CLASSES),
    "classes": CLASSES,
    "img_size": 384,
    "mean": [0.485, 0.456, 0.406],
    "std": [0.229, 0.224, 0.225],
    "test_accuracy": 0.5,
    "weights_file": "best_model.pt",
}))

# Must be set before the app is imported
os.environ.update(
    MODEL_DIR=str(model_dir),
    UPLOAD_DIR=str(_tmp / "uploads"),
    DATABASE_URL=f"sqlite:///{_tmp / 'test.db'}",
    DEVICE="cpu",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def clean_history(client):
    client.delete("/api/history")
    yield
