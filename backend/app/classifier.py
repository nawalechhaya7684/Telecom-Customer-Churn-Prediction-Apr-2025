"""Loads the EfficientNetV2-S model trained in ml/train_colab.ipynb and runs inference."""
import json
import logging
from pathlib import Path

import torch
from PIL import Image
from torchvision import transforms
from torchvision.models import efficientnet_v2_s

from .config import DEVICE

log = logging.getLogger(__name__)


def pick_device(name: str = DEVICE) -> torch.device:
    if name != "auto":
        return torch.device(name)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class WasteClassifier:
    def __init__(self, model_dir: Path):
        with open(model_dir / "model_meta.json") as f:
            meta = json.load(f)
        if meta.get("architecture") != "efficientnet_v2_s":
            raise ValueError(f"Unsupported architecture: {meta.get('architecture')}")

        self.classes: list[str] = meta["classes"]
        self.test_accuracy: float | None = meta.get("test_accuracy")
        self.architecture: str = meta["architecture"]
        self.img_size: int = meta["img_size"]
        self.device = pick_device()

        # Same architecture as training: torchvision EfficientNetV2-S with a new final Linear layer
        model = efficientnet_v2_s(num_classes=len(self.classes))
        weights_path = model_dir / meta.get("weights_file", "best_model.pt")
        state = torch.load(weights_path, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
        self.model = model.eval().to(self.device)

        # Must match eval_tf in the training notebook
        self.preprocess = transforms.Compose([
            transforms.Resize(meta["img_size"]),
            transforms.CenterCrop(meta["img_size"]),
            transforms.ToTensor(),
            transforms.Normalize(meta["mean"], meta["std"]),
        ])

    @torch.inference_mode()
    def predict(self, img: Image.Image, top_k: int = 3) -> list[dict]:
        x = self.preprocess(img.convert("RGB")).unsqueeze(0).to(self.device)
        probs = torch.softmax(self.model(x), dim=1)[0].cpu()
        top = torch.topk(probs, min(top_k, len(self.classes)))
        return [
            {"label": self.classes[i], "confidence": round(p.item(), 4)}
            for p, i in zip(top.values, top.indices)
        ]


def load_classifier(model_dir: Path) -> tuple[WasteClassifier | None, str | None]:
    """Returns (classifier, None) on success or (None, error message) if the model can't be loaded."""
    try:
        clf = WasteClassifier(model_dir)
        log.info("Loaded model with classes %s on %s", clf.classes, clf.device)
        return clf, None
    except FileNotFoundError as e:
        msg = f"Model files not found in {model_dir} ({Path(e.filename).name}). Copy best_model.pt and model_meta.json there."
    except Exception as e:  # corrupt weights, wrong architecture, etc.
        msg = f"Failed to load model: {e}"
    log.warning(msg)
    return None, msg
