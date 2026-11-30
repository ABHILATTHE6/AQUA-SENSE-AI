from io import BytesIO

import pytest

from scripts.ingest_karnataka_groundwater import download_csv


class FakeResponse:
    def __init__(self, body: bytes, content_type: str):
        self._buffer = BytesIO(body)
        self.headers = {
            "Content-Type": content_type,
            "Content-Length": str(len(body)),
        }

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self, size=-1):
        return self._buffer.read(size)


def test_download_csv_persists_bytes_and_hash(monkeypatch, tmp_path):
    body = b"station,timestamp,value\nA,2025-01-01 00:00:00,7.1\n"
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(body, "text/csv; charset=utf-8"),
    )
    destination = tmp_path / "raw" / "sample.csv"
    metadata = download_csv("https://example.test/sample.csv", destination, max_bytes=1024)
    assert destination.read_bytes() == body
    assert metadata["bytes"] == len(body)
    assert metadata["sha256"]
    assert metadata["content_type"] == "text/csv"
    assert not destination.with_suffix(".csv.part").exists()


def test_download_csv_rejects_html_error_page_without_promoting_partial_file(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(b"<html>gateway error</html>", "text/html"),
    )
    destination = tmp_path / "raw" / "sample.csv"
    with pytest.raises(ValueError, match="not a CSV file"):
        download_csv("https://example.test/sample.csv", destination, max_bytes=1024)
    assert not destination.exists()
    assert not destination.with_suffix(".csv.part").exists()
