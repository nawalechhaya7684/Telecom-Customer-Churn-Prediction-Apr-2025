"""Train the waste classifier locally (same pipeline as train_colab.ipynb).

Downloads TrashNet, creates a fixed 70/15/15 split, fine-tunes an ImageNet-pretrained
EfficientNetV2-S in two phases and writes best_model.pt + model_meta.json for the backend.

Examples:
    python train.py                               # full training, outputs in ml/outputs/
    python train.py --copy-to-backend             # also copy the model into backend/models/
    python train.py --head-epochs 1 --ft-epochs 1 --subset 120 --img-size 224   # quick smoke test
"""
import argparse
import json
import random
import shutil
import time
import urllib.request
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import EfficientNet_V2_S_Weights, efficientnet_v2_s

ML_DIR = Path(__file__).resolve().parent
BACKEND_MODEL_DIR = ML_DIR.parent / "backend" / "models"
DATASET_URL = "https://raw.githubusercontent.com/garythung/trashnet/master/data/dataset-resized.zip"
IMG_EXTS = {".jpg", ".jpeg", ".png"}
MEAN = [0.485, 0.456, 0.406]   # ImageNet normalization
STD = [0.229, 0.224, 0.225]


def parse_args():
    p = argparse.ArgumentParser(description="Train EfficientNetV2-S on TrashNet")
    p.add_argument("--data-dir", type=Path, default=ML_DIR / "data")
    p.add_argument("--out-dir", type=Path, default=ML_DIR / "outputs")
    p.add_argument("--img-size", type=int, default=384)
    p.add_argument("--batch-size", type=int, default=32, help="lower to 16 or 8 if you run out of memory")
    p.add_argument("--head-epochs", type=int, default=5, help="phase 1: classifier head only")
    p.add_argument("--ft-epochs", type=int, default=20, help="phase 2: full fine-tuning")
    p.add_argument("--patience", type=int, default=5, help="early stopping patience in phase 2")
    p.add_argument("--num-workers", type=int, default=4)
    p.add_argument("--device", default="auto", help="auto, cuda, mps or cpu")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--subset", type=int, default=0, help="use only N images (for quick tests)")
    p.add_argument("--copy-to-backend", action="store_true", help="copy the trained model into backend/models/")
    return p.parse_args()


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def pick_device(name):
    if name != "auto":
        return torch.device(name)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


# ---------------------------------------------------------------- data

def prepare_dataset(data_dir: Path) -> Path:
    """Downloads and extracts TrashNet (once). Returns the folder containing the class folders."""
    data_dir.mkdir(parents=True, exist_ok=True)
    zip_path = data_dir / "dataset-resized.zip"
    if not (zip_path.exists() and zipfile.is_zipfile(zip_path)):
        print(f"Downloading TrashNet to {zip_path} ...")
        urllib.request.urlretrieve(DATASET_URL, zip_path)
        if not zipfile.is_zipfile(zip_path):
            raise RuntimeError("Download failed: file is not a valid zip")

    extract_dir = data_dir / "trashnet"
    if not extract_dir.exists():
        print("Extracting ...")
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(extract_dir)

    candidates = [p for p in [extract_dir, *extract_dir.rglob("*")]
                  if p.is_dir() and (p / "glass").is_dir() and "__MACOSX" not in p.parts]
    if not candidates:
        raise RuntimeError(f"Could not find class folders in {extract_dir}")
    return candidates[0]


def make_splits(data_root: Path, classes, splits_csv: Path, seed: int) -> pd.DataFrame:
    if splits_csv.exists():
        print(f"Using existing split {splits_csv}")
        return pd.read_csv(splits_csv)

    rows = [(str(f.relative_to(data_root)), c)
            for c in classes
            for f in sorted((data_root / c).iterdir())
            if f.suffix.lower() in IMG_EXTS]
    df = pd.DataFrame(rows, columns=["path", "label"])
    train_df, temp_df = train_test_split(df, test_size=0.30, stratify=df["label"], random_state=seed)
    val_df, test_df = train_test_split(temp_df, test_size=0.50, stratify=temp_df["label"], random_state=seed)
    df = pd.concat([train_df.assign(split="train"),
                    val_df.assign(split="val"),
                    test_df.assign(split="test")]).reset_index(drop=True)
    df.to_csv(splits_csv, index=False)
    print(f"Saved new split to {splits_csv}")
    return df


class WasteDataset(Dataset):
    def __init__(self, frame, data_root, class_to_idx, transform):
        self.paths = [data_root / p for p in frame["path"]]
        self.labels = [class_to_idx[l] for l in frame["label"]]
        self.transform = transform

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        img = Image.open(self.paths[i]).convert("RGB")
        return self.transform(img), self.labels[i]


def build_transforms(img_size):
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(img_size, scale=(0.6, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(20),
        transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.3, hue=0.05),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    # The backend uses exactly this preprocessing at inference time
    eval_tf = transforms.Compose([
        transforms.Resize(img_size),
        transforms.CenterCrop(img_size),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    return train_tf, eval_tf


# ---------------------------------------------------------------- training

class Trainer:
    def __init__(self, model, criterion, device, loaders, best_path):
        self.model = model
        self.criterion = criterion
        self.device = device
        self.loaders = loaders
        self.best_path = best_path
        self.use_amp = device.type == "cuda"
        self.scaler = torch.amp.GradScaler("cuda", enabled=self.use_amp)
        self.history = []
        self.best_val_acc = 0.0

    def run_epoch(self, loader, train, optimizer=None, scheduler=None, backbone_frozen=False):
        self.model.train(train)
        if train and backbone_frozen:
            self.model.features.eval()   # keep pretrained BatchNorm statistics
        total_loss, correct, n = 0.0, 0, 0
        with torch.set_grad_enabled(train):
            for x, y in loader:
                x, y = x.to(self.device, non_blocking=True), y.to(self.device, non_blocking=True)
                with torch.autocast(device_type=self.device.type, dtype=torch.float16, enabled=self.use_amp):
                    logits = self.model(x)
                    loss = self.criterion(logits, y)
                if train:
                    optimizer.zero_grad(set_to_none=True)
                    self.scaler.scale(loss).backward()
                    self.scaler.step(optimizer)
                    self.scaler.update()
                    scheduler.step()
                total_loss += loss.item() * x.size(0)
                correct += (logits.argmax(1) == y).sum().item()
                n += x.size(0)
        return total_loss / n, correct / n

    def fit(self, phase, epochs, optimizer, scheduler, backbone_frozen=False, patience=None):
        stale = 0
        for epoch in range(1, epochs + 1):
            t0 = time.time()
            tr_loss, tr_acc = self.run_epoch(self.loaders["train"], True, optimizer, scheduler, backbone_frozen)
            va_loss, va_acc = self.run_epoch(self.loaders["val"], False)
            self.history.append(dict(phase=phase, epoch=len(self.history) + 1, train_loss=tr_loss,
                                     train_acc=tr_acc, val_loss=va_loss, val_acc=va_acc))
            improved = va_acc > self.best_val_acc
            if improved:
                self.best_val_acc = va_acc
                torch.save(self.model.state_dict(), self.best_path)
                stale = 0
            else:
                stale += 1
            print(f"[{phase}] epoch {epoch:2d}/{epochs} | train loss {tr_loss:.3f} acc {tr_acc:.3f} | "
                  f"val loss {va_loss:.3f} acc {va_acc:.3f} | {time.time() - t0:.0f}s"
                  + ("  <- saved best" if improved else ""))
            if patience is not None and stale >= patience:
                print(f"Early stopping: no val improvement for {patience} epochs")
                break


def plot_history(history, head_epochs, path):
    hist = pd.DataFrame(history)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))
    ax1.plot(hist["epoch"], hist["train_loss"], label="train")
    ax1.plot(hist["epoch"], hist["val_loss"], label="val")
    ax1.set_title("Loss"); ax1.set_xlabel("epoch"); ax1.legend()
    ax2.plot(hist["epoch"], hist["train_acc"], label="train")
    ax2.plot(hist["epoch"], hist["val_acc"], label="val")
    ax2.set_title("Accuracy"); ax2.set_xlabel("epoch"); ax2.legend()
    for ax in (ax1, ax2):
        ax.axvline(head_epochs + 0.5, color="gray", ls="--", lw=1)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


@torch.no_grad()
def evaluate(model, loader, device):
    model.eval()
    y_true, y_pred = [], []
    for x, y in loader:
        y_pred += model(x.to(device)).argmax(1).cpu().tolist()
        y_true += y.tolist()
    return y_true, y_pred


# ---------------------------------------------------------------- main

def main():
    args = parse_args()
    seed_everything(args.seed)
    device = pick_device(args.device)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Device: {device}")

    data_root = prepare_dataset(args.data_dir)
    classes = sorted(d.name for d in data_root.iterdir() if d.is_dir() and not d.name.startswith("."))
    class_to_idx = {c: i for i, c in enumerate(classes)}

    df = make_splits(data_root, classes, args.data_dir / "splits.csv", args.seed)
    if args.subset:
        # Keep the class/split proportions, at least one image per group
        frac = min(1.0, args.subset / len(df))
        df = pd.concat(g.sample(max(1, round(len(g) * frac)), random_state=args.seed)
                       for _, g in df.groupby(["split", "label"]))
    print(pd.crosstab(df["label"], df["split"], margins=True))

    train_tf, eval_tf = build_transforms(args.img_size)
    splits = {s: df[df["split"] == s] for s in ("train", "val", "test")}
    datasets = {
        "train": WasteDataset(splits["train"], data_root, class_to_idx, train_tf),
        "val": WasteDataset(splits["val"], data_root, class_to_idx, eval_tf),
        "test": WasteDataset(splits["test"], data_root, class_to_idx, eval_tf),
    }
    loaders = {
        s: DataLoader(ds, batch_size=args.batch_size, shuffle=(s == "train"), num_workers=args.num_workers,
                      pin_memory=device.type == "cuda", persistent_workers=args.num_workers > 0)
        for s, ds in datasets.items()
    }

    model = efficientnet_v2_s(weights=EfficientNet_V2_S_Weights.IMAGENET1K_V1)
    # Replace only the final Linear layer so the backend can rebuild it with efficientnet_v2_s(num_classes=N)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(classes))
    model = model.to(device)

    counts = splits["train"]["label"].value_counts().reindex(classes, fill_value=1).values
    class_weights = torch.tensor(counts.sum() / (len(classes) * counts), dtype=torch.float32, device=device)
    criterion = nn.CrossEntropyLoss(weight=class_weights, label_smoothing=0.1)

    best_path = args.out_dir / "best_model.pt"
    trainer = Trainer(model, criterion, device, loaders, best_path)
    steps = len(loaders["train"])

    # Phase 1: head only
    for p in model.features.parameters():
        p.requires_grad = False
    opt = torch.optim.AdamW(model.classifier.parameters(), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, args.head_epochs * steps))
    trainer.fit("head", args.head_epochs, opt, sched, backbone_frozen=True)

    # Phase 2: full fine-tuning
    for p in model.parameters():
        p.requires_grad = True
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, args.ft_epochs * steps))
    trainer.fit("finetune", args.ft_epochs, opt, sched, patience=args.patience)
    print(f"Best val accuracy: {trainer.best_val_acc:.4f}")

    plot_history(trainer.history, args.head_epochs, args.out_dir / "training_curves.png")
    pd.DataFrame(trainer.history).to_csv(args.out_dir / "history.csv", index=False)

    # Evaluate the best checkpoint on the held-out test set
    model.load_state_dict(torch.load(best_path, map_location=device, weights_only=True))
    y_true, y_pred = evaluate(model, loaders["test"], device)
    labels = list(range(len(classes)))
    test_acc = accuracy_score(y_true, y_pred)
    print(f"\nTest accuracy: {test_acc:.4f}\n")
    print(classification_report(y_true, y_pred, labels=labels, target_names=classes, digits=3, zero_division=0))

    cm = confusion_matrix(y_true, y_pred, labels=labels)
    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay(cm, display_labels=classes).plot(ax=ax, cmap="Blues", colorbar=False)
    plt.xticks(rotation=45)
    ax.set_title(f"Test confusion matrix (acc = {test_acc:.3f})")
    fig.tight_layout()
    fig.savefig(args.out_dir / "confusion_matrix.png", dpi=120)
    plt.close(fig)

    report = classification_report(y_true, y_pred, labels=labels, target_names=classes,
                                   output_dict=True, zero_division=0)
    with open(args.out_dir / "metrics.json", "w") as f:
        json.dump({"test_accuracy": test_acc, "best_val_accuracy": trainer.best_val_acc,
                   "report": report, "confusion_matrix": cm.tolist()}, f, indent=2)

    meta = {
        "architecture": "efficientnet_v2_s",
        "num_classes": len(classes),
        "classes": classes,
        "img_size": args.img_size,
        "mean": MEAN,
        "std": STD,
        "test_accuracy": round(test_acc, 4),
        "weights_file": "best_model.pt",
    }
    with open(args.out_dir / "model_meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    print(f"Saved model and reports to {args.out_dir}")

    if args.copy_to_backend:
        BACKEND_MODEL_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("best_model.pt", "model_meta.json"):
            shutil.copy2(args.out_dir / name, BACKEND_MODEL_DIR / name)
        print(f"Copied model to {BACKEND_MODEL_DIR} — restart the backend to load it")


if __name__ == "__main__":
    main()
