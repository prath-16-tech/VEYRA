"""HTTP API with FastAPI's TestClient."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from tests.conftest import image_bytes


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def base_dir(tmp_path: Path, monkeypatch) -> Path:
    base = tmp_path / "uploads"
    base.mkdir()
    monkeypatch.setenv("OCR_BASE_DIR", str(base))
    get_settings.cache_clear()
    return base


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_lists_both_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/ocr/extract" in paths and "/ocr/extract-path" in paths and "/extract" in paths
    assert client.get("/docs").status_code == 200


def test_engine_info(client):
    info = client.get("/ocr/engine").json()
    assert info["engine"] == "fake" and info["available"] is True


def test_extract_upload(client, doc_image, fake_engine):
    response = client.post(
        "/ocr/extract",
        files={"file": ("rx.png", image_bytes(doc_image), "image/png")},
        data={"document_type": "prescription", "document_id": "doc-42"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["extraction_status"] == "completed"
    assert body["document_id"] == "doc-42"
    assert body["structured_data"]["medications"][0]["medicineName"] == "Paracetamol"


def test_extract_upload_without_document_type(client, doc_image, fake_engine):
    response = client.post("/ocr/extract", files={"file": ("rx.png", image_bytes(doc_image), "image/png")})
    assert response.status_code == 200
    assert response.json()["structured_data"]["document_type"] == "prescription"


def test_extract_upload_corrupt_file(client, fake_engine):
    response = client.post("/ocr/extract", files={"file": ("x.png", b"not really a png", "image/png")})
    assert response.status_code == 200
    body = response.json()
    assert body["extraction_status"] == "failed"
    assert body["structured_data"]["error"] == "unsupported file type; send a PDF, JPEG, PNG or WebP file"


def test_extract_upload_missing_file_is_422(client):
    assert client.post("/ocr/extract", data={"document_type": "prescription"}).status_code == 422


def test_extract_upload_too_large(client, monkeypatch, fake_engine):
    monkeypatch.setenv("OCR_MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    big = b"%PDF-1.4" + b"0" * (1024 * 1024 + 10)
    body = client.post("/ocr/extract", files={"file": ("big.pdf", big, "application/pdf")}).json()
    assert body["extraction_status"] == "failed" and "larger than 1 MB" in body["structured_data"]["error"]


def test_extract_path_relative_and_absolute(client, base_dir, doc_image, fake_engine):
    target = base_dir / "patient-1" / "doc.png"
    target.parent.mkdir()
    target.write_bytes(image_bytes(doc_image))
    for path in ("patient-1/doc.png", str(target)):
        response = client.post(
            "/ocr/extract-path", json={"document_id": "d1", "storage_path": path, "document_type": "prescription"}
        )
        assert response.status_code == 200, path
        body = response.json()
        assert body["extraction_status"] == "completed" and body["document_id"] == "d1"


@pytest.mark.parametrize("path", ["../secret.png", "patient-1/../../secret.png"])
def test_extract_path_rejects_traversal(client, base_dir, doc_image, path, fake_engine):
    (base_dir.parent / "secret.png").write_bytes(image_bytes(doc_image))
    response = client.post("/ocr/extract-path", json={"storage_path": path, "document_type": "prescription"})
    assert response.status_code == 400
    assert response.json()["extraction_status"] == "failed"


def test_extract_path_rejects_absolute_outside(client, base_dir, tmp_path, doc_image, fake_engine):
    outside = tmp_path / "elsewhere.png"
    outside.write_bytes(image_bytes(doc_image))
    response = client.post("/ocr/extract-path", json={"storage_path": str(outside)})
    assert response.status_code == 400


def test_extract_path_missing_file(client, base_dir, fake_engine):
    response = client.post("/ocr/extract-path", json={"storage_path": "nope.png"})
    assert response.status_code == 404
    assert response.json()["structured_data"]["error"] == "file not found"


def test_extract_path_corrupt_file(client, base_dir, fake_engine):
    (base_dir / "bad.pdf").write_bytes(b"%PDF-1.4 broken")
    response = client.post("/ocr/extract-path", json={"storage_path": "bad.pdf"})
    assert response.status_code == 200
    assert response.json()["extraction_status"] == "failed"


def test_backend_compat_extract(client, doc_image, fake_engine):
    response = client.post(
        "/extract", files={"file": ("rx.png", image_bytes(doc_image), "image/png")}, data={"document_type": "general"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["raw_text"] == body["extracted_text"]
    assert body["structured_fields"] == body["structured_data"]
    assert body["engine_version"] == "fake-fake-1"


def test_backend_compat_failure_is_422(client, fake_engine):
    response = client.post("/extract", files={"file": ("x.txt", b"hello", "text/plain")})
    assert response.status_code == 422
    assert response.json()["extraction_status"] == "failed"
