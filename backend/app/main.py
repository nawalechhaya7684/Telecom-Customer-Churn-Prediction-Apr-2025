import csv
import io
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .class_info import CLASS_INFO, info_for
from .classifier import load_classifier
from .config import CORS_ORIGINS, MAX_UPLOAD_BYTES, MODEL_DIR, REVIEW_THRESHOLD, TOP_K, UPLOAD_DIR
from .db import Prediction, get_db, init_db
from .schemas import HealthOut, HistoryOut, PredictionOut, StatsOut

logging.basicConfig(level=logging.INFO)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.classifier, app.state.model_error = load_classifier(MODEL_DIR)
    yield


app = FastAPI(title="Waste Classification API", version="1.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


def to_out(row: Prediction) -> PredictionOut:
    return PredictionOut(
        id=row.id,
        filename=row.filename,
        image_url=f"/uploads/{row.image_path}",
        label=row.label,
        confidence=row.confidence,
        needs_review=row.confidence < REVIEW_THRESHOLD,
        inference_ms=row.inference_ms,
        top_k=json.loads(row.top_k_json),
        info=info_for(row.label),
        created_at=row.created_at,
    )


def get_or_404(db: Session, prediction_id: int) -> Prediction:
    row = db.get(Prediction, prediction_id)
    if row is None:
        raise HTTPException(404, "Record not found")
    return row


def delete_image(row: Prediction):
    (UPLOAD_DIR / row.image_path).unlink(missing_ok=True)


def filtered_query(label: str | None, status: str | None):
    query = select(Prediction)
    if label:
        query = query.where(Prediction.label == label)
    if status == "review":
        query = query.where(Prediction.confidence < REVIEW_THRESHOLD)
    elif status == "accepted":
        query = query.where(Prediction.confidence >= REVIEW_THRESHOLD)
    return query.order_by(Prediction.created_at.desc(), Prediction.id.desc())


@app.get("/api/health", response_model=HealthOut)
def health(request: Request):
    clf = request.app.state.classifier
    classes = clf.classes if clf else list(CLASS_INFO)
    return HealthOut(
        status="ok",
        model_loaded=clf is not None,
        model_error=request.app.state.model_error,
        device=str(clf.device) if clf else None,
        architecture=clf.architecture if clf else None,
        img_size=clf.img_size if clf else None,
        classes=classes,
        class_info={c: info_for(c) for c in classes},
        test_accuracy=clf.test_accuracy if clf else None,
        review_threshold=REVIEW_THRESHOLD,
    )


@app.post("/api/predict", response_model=PredictionOut, status_code=201)
async def predict(request: Request, file: UploadFile = File(...), db: Session = Depends(get_db)):
    clf = request.app.state.classifier
    if clf is None:
        raise HTTPException(503, request.app.state.model_error or "Model not loaded")

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(400, "Uploaded file is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"Image is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")

    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")  # respect camera rotation
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "File is not a supported image (use JPG, PNG or WEBP)")

    start = time.perf_counter()
    top_k = await run_in_threadpool(clf.predict, img, TOP_K)
    inference_ms = round((time.perf_counter() - start) * 1000, 1)

    # Store a normalized JPEG copy (also strips EXIF metadata such as GPS location)
    image_name = f"{uuid.uuid4().hex}.jpg"
    await run_in_threadpool(img.save, UPLOAD_DIR / image_name, "JPEG", quality=90)

    row = Prediction(
        filename=(file.filename or "upload")[:255],
        image_path=image_name,
        label=top_k[0]["label"],
        confidence=top_k[0]["confidence"],
        top_k_json=json.dumps(top_k),
        inference_ms=inference_ms,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return to_out(row)


@app.get("/api/history", response_model=HistoryOut)
def history(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    label: str | None = None,
    status: Literal["accepted", "review"] | None = None,
    db: Session = Depends(get_db),
):
    query = filtered_query(label, status)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.scalars(query.limit(limit).offset(offset)).all()
    return HistoryOut(items=[to_out(r) for r in rows], total=total)


@app.get("/api/history/export")
def export_history(
    label: str | None = None,
    status: Literal["accepted", "review"] | None = None,
    db: Session = Depends(get_db),
):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["record_id", "timestamp_utc", "filename", "class", "stream_code", "stream",
                     "confidence", "status", "inference_ms"])
    for row in db.scalars(filtered_query(label, status)).all():
        out = to_out(row)
        writer.writerow([
            out.id, out.created_at.isoformat(), out.filename, out.label, out.info.code, out.info.stream,
            f"{out.confidence:.4f}", "review" if out.needs_review else "accepted", out.inference_ms,
        ])
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="classification_records.csv"'},
    )


@app.get("/api/history/{prediction_id}", response_model=PredictionOut)
def get_prediction(prediction_id: int, db: Session = Depends(get_db)):
    return to_out(get_or_404(db, prediction_id))


@app.delete("/api/history/{prediction_id}", status_code=204)
def delete_prediction(prediction_id: int, db: Session = Depends(get_db)):
    row = get_or_404(db, prediction_id)
    delete_image(row)
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@app.delete("/api/history", status_code=204)
def clear_history(db: Session = Depends(get_db)):
    for row in db.scalars(select(Prediction)).all():
        delete_image(row)
        db.delete(row)
    db.commit()
    return Response(status_code=204)


@app.get("/api/stats", response_model=StatsOut)
def stats(request: Request, db: Session = Depends(get_db)):
    clf = request.app.state.classifier
    classes = clf.classes if clf else list(CLASS_INFO)
    counts = dict(db.execute(select(Prediction.label, func.count()).group_by(Prediction.label)).all())
    avg_conf, avg_ms = db.execute(select(func.avg(Prediction.confidence), func.avg(Prediction.inference_ms))).one()
    review_count = db.scalar(select(func.count()).where(Prediction.confidence < REVIEW_THRESHOLD))

    histogram = [0] * 10
    for (conf,) in db.execute(select(Prediction.confidence)):
        histogram[min(int(conf * 10), 9)] += 1

    return StatsOut(
        total=sum(counts.values()),
        per_class={c: counts.get(c, 0) for c in classes},
        avg_confidence=round(avg_conf, 4) if avg_conf is not None else None,
        avg_inference_ms=round(avg_ms, 1) if avg_ms is not None else None,
        recyclable_count=sum(n for label, n in counts.items() if info_for(label)["recyclable"]),
        review_count=review_count,
        review_threshold=REVIEW_THRESHOLD,
        confidence_histogram=histogram,
    )
