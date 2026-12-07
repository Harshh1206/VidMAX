from pathlib import Path
from typing import Any

import pytest

from app.core.errors import (
    DownloadNotAuthorizedError,
    MetadataUnavailableError,
    ProcessingError,
    UnsupportedPlatformError,
)
from app.core.urls import URLGuard
from app.providers.ytdlp import YtDlpAcquisitionAdapter

GUARD = URLGuard()
ALLOWED = frozenset({"www.facebook.com"})
URL = "https://www.facebook.com/watch?v=123456789"

INFO: dict[str, Any] = {
    "title": "Sample Facebook title",
    "uploader": "Sample author",
    "thumbnail": "https://scontent.example/thumb.jpg",
    "duration": 42,
    "formats": [
        {
            "format_id": "sd",
            "ext": "mp4",
            "vcodec": "avc1.4d401f",
            "acodec": "mp4a.40.2",
            "width": 640,
            "height": 360,
            "fps": 30,
            "tbr": 500,
            "filesize": 1000,
        },
        {
            "format_id": "hd",
            "ext": "mp4",
            "vcodec": "h264",
            "acodec": "none",
            "width": 1280,
            "height": 720,
            "fps": 30,
            "tbr": 2000,
            "filesize": 2000,
        },
        {
            "format_id": "audio",
            "ext": "m4a",
            "vcodec": "none",
            "acodec": "mp4a.40.2",
            "tbr": 128,
        },
    ],
}


class FakeYdl:
    def __init__(self, options: dict[str, Any], info: dict[str, Any] | None) -> None:
        self.options = options
        self.info = info
        self.calls: list[tuple[str, bool]] = []

    def extract_info(self, url: str, download: bool = False) -> dict[str, Any]:
        self.calls.append((url, download))
        if not download:
            if self.info is None:
                raise RuntimeError("network failure")
            return self.info
        template = self.options["outtmpl"]["default"]
        path = Path(template.replace("%(ext)s", "mp4"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"downloaded-facebook-video")
        return {"requested_downloads": [{"filepath": str(path)}]}


def make_adapter(info: dict[str, Any] | None = INFO, **overrides: Any):
    captured: list[FakeYdl] = []

    def factory(options: dict[str, Any]) -> FakeYdl:
        ydl = FakeYdl(options, info)
        captured.append(ydl)
        return ydl

    adapter = YtDlpAcquisitionAdapter(
        enabled=True,
        download_timeout_seconds=10,
        max_download_bytes=1024 * 1024,
        ydl_factory=factory,
        **overrides,
    )
    return adapter, captured


async def test_list_candidates_maps_formats_and_skips_audio() -> None:
    adapter, _ = make_adapter()
    candidates = await adapter.list_candidates(URL)
    assert [candidate.identifier for candidate in candidates] == ["sd", "hd"]
    by_id = {candidate.identifier: candidate for candidate in candidates}
    assert by_id["sd"].has_audio is True
    assert by_id["sd"].height == 360
    assert by_id["hd"].has_audio is False
    assert by_id["hd"].codec == "h264"
    assert all(candidate.kind == "video" for candidate in candidates)


async def test_metadata_uses_extracted_info() -> None:
    adapter, _ = make_adapter()
    metadata = await adapter.metadata(URL)
    assert metadata.title == "Sample Facebook title"
    assert metadata.author == "Sample author"
    assert metadata.thumbnail_url == "https://scontent.example/thumb.jpg"
    assert metadata.duration_seconds == 42


async def test_metadata_failure_is_mapped() -> None:
    adapter, _ = make_adapter(info=None)
    with pytest.raises(MetadataUnavailableError):
        await adapter.list_candidates(URL)


async def test_acquire_downloads_single_file_for_convert(tmp_path: Path) -> None:
    adapter, captured = make_adapter()
    result = await adapter.acquire(
        URL,
        GUARD,
        ALLOWED,
        quality=None,
        destination_factory=lambda role, suffix: tmp_path / f"{role}.{suffix}",
        format_id="hd",
    )
    assert result.operation == "convert"
    assert result.roles == ("video",)
    assert len(result.inputs) == 1
    assert result.inputs[0].is_file()
    assert captured
    assert captured[-1].options["format"] == "hd+bestaudio/best"


async def test_acquire_prefers_combined_format_with_audio(tmp_path: Path) -> None:
    adapter, captured = make_adapter()
    await adapter.acquire(
        URL,
        GUARD,
        ALLOWED,
        quality=None,
        destination_factory=lambda role, suffix: tmp_path / f"{role}.{suffix}",
        format_id="sd",
    )
    assert captured[-1].options["format"] == "sd"


async def test_acquire_rejects_disallowed_host(tmp_path: Path) -> None:
    adapter, _ = make_adapter()
    with pytest.raises(UnsupportedPlatformError):
        await adapter.acquire(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            GUARD,
            ALLOWED,
            quality=None,
            destination_factory=lambda role, suffix: tmp_path / f"{role}.{suffix}",
        )


async def test_acquire_rejects_unknown_format(tmp_path: Path) -> None:
    adapter, _ = make_adapter()
    with pytest.raises(ProcessingError):
        await adapter.acquire(
            URL,
            GUARD,
            ALLOWED,
            quality=None,
            destination_factory=lambda role, suffix: tmp_path / f"{role}.{suffix}",
            format_id="missing",
        )


async def test_disabled_adapter_refuses_work() -> None:
    adapter = YtDlpAcquisitionAdapter(enabled=False, ydl_factory=lambda options: FakeYdl(options, INFO))
    with pytest.raises(DownloadNotAuthorizedError):
        await adapter.list_candidates(URL)
