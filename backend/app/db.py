from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, String, Text, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def utcnow():
    return datetime.now(timezone.utc)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))        # original upload name
    image_path: Mapped[str] = mapped_column(String(255))      # file name inside UPLOAD_DIR
    label: Mapped[str] = mapped_column(String(32), index=True)
    confidence: Mapped[float] = mapped_column(Float, index=True)
    top_k_json: Mapped[str] = mapped_column(Text)             # [{"label": ..., "confidence": ...}, ...]
    inference_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


def init_db():
    Base.metadata.create_all(engine)
    # Databases created by an earlier version lack the inference_ms column
    columns = {c["name"] for c in inspect(engine).get_columns("predictions")}
    if "inference_ms" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE predictions ADD COLUMN inference_ms FLOAT"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
