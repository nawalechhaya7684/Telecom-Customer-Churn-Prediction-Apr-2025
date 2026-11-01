import io
import os
from pathlib import Path

from PIL import Image

from conftest import CLASSES


def make_image(fmt="JPEG", size=(512, 384), color=(120, 160, 90)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


def upload(client, data, name="bottle.jpg", mime="image/jpeg"):
    return client.post("/api/predict", files={"file": (name, data, mime)})


def test_health(client):
    body = client.get("/api/health").json()
    assert body["model_loaded"] is True
    assert body["classes"] == CLASSES
    assert body["device"] == "cpu"
    assert body["architecture"] == "efficientnet_v2_s"
    assert set(body["class_info"]) == set(CLASSES)
    assert body["class_info"]["trash"]["recyclable"] is False


def test_predict_saves_to_history(client):
    res = upload(client, make_image())
    assert res.status_code == 201
    body = res.json()
    assert body["label"] in CLASSES
    assert len(body["top_k"]) == 3
    assert body["top_k"][0]["label"] == body["label"]
    assert 0 <= sum(s["confidence"] for s in body["top_k"]) <= 1.0001
    assert body["info"]["display_name"] and body["info"]["code"]
    assert body["inference_ms"] > 0
    # Untrained weights give ~uniform probabilities, far below the review threshold
    assert body["needs_review"] is True
    assert body["created_at"].endswith(("Z", "+00:00"))

    img = client.get(body["image_url"])
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg"

    hist = client.get("/api/history").json()
    assert hist["total"] == 1 and hist["items"][0]["id"] == body["id"]


def test_predict_png(client):
    assert upload(client, make_image("PNG"), "can.png", "image/png").status_code == 201


def test_rejects_non_image(client):
    res = upload(client, b"definitely not an image", "notes.txt", "text/plain")
    assert res.status_code == 400


def test_rejects_empty_file(client):
    assert upload(client, b"").status_code == 400


def test_stats(client):
    for _ in range(3):
        upload(client, make_image())
    body = client.get("/api/stats").json()
    assert body["total"] == 3
    assert set(body["per_class"]) == set(CLASSES)
    assert sum(body["per_class"].values()) == 3
    assert 0 < body["avg_confidence"] <= 1
    assert body["avg_inference_ms"] > 0
    assert body["review_count"] == 3
    assert sum(body["confidence_histogram"]) == 3
    assert body["recyclable_count"] == sum(n for c, n in body["per_class"].items() if c != "trash")


def test_history_pagination_and_filter(client):
    ids = [upload(client, make_image()).json()["id"] for _ in range(3)]
    page = client.get("/api/history", params={"limit": 2}).json()
    assert page["total"] == 3 and [i["id"] for i in page["items"]] == ids[::-1][:2]

    label = page["items"][0]["label"]
    filtered = client.get("/api/history", params={"label": label}).json()
    assert all(i["label"] == label for i in filtered["items"])

    assert client.get("/api/history", params={"status": "review"}).json()["total"] == 3
    assert client.get("/api/history", params={"status": "accepted"}).json()["total"] == 0
    assert client.get("/api/history", params={"status": "bogus"}).status_code == 422


def test_export_csv(client):
    ids = [upload(client, make_image()).json()["id"] for _ in range(2)]
    res = client.get("/api/history/export")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
    lines = res.text.strip().splitlines()
    assert lines[0].startswith("record_id,timestamp_utc")
    assert len(lines) == 3
    assert lines[1].split(",")[0] == str(ids[-1])


def test_delete_removes_row_and_file(client):
    body = upload(client, make_image()).json()
    image_file = Path(os.environ["UPLOAD_DIR"]) / Path(body["image_url"]).name
    assert image_file.exists()

    assert client.delete(f"/api/history/{body['id']}").status_code == 204
    assert client.get(f"/api/history/{body['id']}").status_code == 404
    assert not image_file.exists()
    assert client.delete(f"/api/history/{body['id']}").status_code == 404


def test_predict_without_model_returns_503(client):
    clf = client.app.state.classifier
    client.app.state.classifier = None
    try:
        assert upload(client, make_image()).status_code == 503
    finally:
        client.app.state.classifier = clf
