from datetime import datetime, timezone

from pydantic import BaseModel, field_validator


class ClassScore(BaseModel):
    label: str
    confidence: float


class ClassInfo(BaseModel):
    display_name: str
    code: str
    stream: str
    recyclable: bool
    handling: str


class PredictionOut(BaseModel):
    id: int
    filename: str
    image_url: str
    label: str
    confidence: float
    needs_review: bool
    inference_ms: float | None
    top_k: list[ClassScore]
    info: ClassInfo
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def assume_utc(cls, v: datetime) -> datetime:
        # SQLite stores naive datetimes; they are always UTC
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


class HistoryOut(BaseModel):
    items: list[PredictionOut]
    total: int


class StatsOut(BaseModel):
    total: int
    per_class: dict[str, int]
    avg_confidence: float | None
    avg_inference_ms: float | None
    recyclable_count: int
    review_count: int
    review_threshold: float
    confidence_histogram: list[int]   # 10 buckets: [0-10%), [10-20%), ... [90-100%]


class HealthOut(BaseModel):
    status: str
    model_loaded: bool
    model_error: str | None
    device: str | None
    architecture: str | None
    img_size: int | None
    classes: list[str]
    class_info: dict[str, ClassInfo]
    test_accuracy: float | None
    review_threshold: float
