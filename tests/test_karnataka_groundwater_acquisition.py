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


class InterruptedResponse(FakeResponse):
    def __init__(self, body: bytes, content_type: str, *, etag: str, status: int = 200, content_range: str | None = None):
        super().__init__(body, content_type)
        self.status = status
        self.headers["ETag"] = etag
        if content_range:
            self.headers["Content-Range"] = content_range
        self.calls = 0

    def read(self, size=-1):
        self.calls += 1
        if self.calls == 1:
            return super().read(4)
        raise OSError("simulated connection reset")


def test_interrupted_download_can_resume_with_matching_etag(monkeypatch, tmp_path):
    body = b"abcdefghij"
    destination = tmp_path / "raw" / "resumable.csv"
    first = InterruptedResponse(body, "text/csv", etag='"v1"')
    monkeypatch.setattr(
        "urllib.request.urlopen", lambda *args, **kwargs: first
    )
    with pytest.raises(OSError, match="simulated connection reset"):
        download_csv("https://example.test/resumable.csv", destination, max_bytes=1024)

    partial = destination.with_suffix(".csv.part")
    assert partial.read_bytes() == body[:4]
    assert partial.with_name(partial.name + ".json").is_file()

    request_headers = {}
    remaining = FakeResponse(body[4:], "text/csv")
    remaining.status = 206
    remaining.headers["ETag"] = '"v1"'
    remaining.headers["Content-Range"] = "bytes 4-9/10"

    def resume_urlopen(request, **kwargs):
        request_headers["range"] = request.get_header("Range")
        request_headers["if_range"] = request.get_header("If-range")
        return remaining

    monkeypatch.setattr("urllib.request.urlopen", resume_urlopen)
    metadata = download_csv(
        "https://example.test/resumable.csv", destination, max_bytes=1024
    )
    assert destination.read_bytes() == body
    assert metadata["resumed"] is True
    assert metadata["resumed_from_bytes"] == 4
    assert request_headers == {"range": "bytes=4-", "if_range": '"v1"'}
    assert not partial.exists()
    assert not partial.with_name(partial.name + ".json").exists()


def test_resume_restarts_safely_when_server_ignores_range(monkeypatch, tmp_path):
    body = b"complete-file"
    destination = tmp_path / "raw" / "restart.csv"
    first = InterruptedResponse(body, "text/csv", etag='"v1"')
    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: first)
    with pytest.raises(OSError):
        download_csv("https://example.test/restart.csv", destination, max_bytes=1024)

    restarted = FakeResponse(body, "text/csv")
    restarted.status = 200
    restarted.headers["ETag"] = '"v2"'
    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: restarted)
    metadata = download_csv(
        "https://example.test/restart.csv", destination, max_bytes=1024
    )
    assert destination.read_bytes() == body
    assert metadata["resumed"] is False
    assert metadata["resumed_from_bytes"] == 0


def test_resume_discards_partial_when_url_or_validator_does_not_match(tmp_path, monkeypatch):
    destination = tmp_path / "raw" / "mismatch.csv"
    destination.parent.mkdir(parents=True)
    partial = destination.with_suffix(".csv.part")
    state_path = partial.with_name(partial.name + ".json")
    partial.write_bytes(b"old")
    state_path.write_text(
        '{"url":"https://example.test/old.csv","etag":"\\"v1\\""}',
        encoding="utf-8",
    )
    complete = FakeResponse(b"new-file", "text/csv")
    seen = {}
    def fresh_urlopen(request, **kwargs):
        seen["range"] = request.get_header("Range")
        return complete
    monkeypatch.setattr("urllib.request.urlopen", fresh_urlopen)
    download_csv("https://example.test/new.csv", destination, max_bytes=1024)
    assert destination.read_bytes() == b"new-file"
    assert seen["range"] is None
