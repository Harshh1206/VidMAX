import os
import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.urls import URLGuard
from app.main import create_app
from app.processing.base import Operation, ProcessingAdapter, ProcessingRequest, ProcessingResult
from app.processing.streams import StreamCandidate
from app.providers.acquisition import (
    PytubefixAcquisitionAdapter,
    StreamAcquisitionAdapter,
    StreamAcquisitionResult,
)
from app.providers.facebook import FacebookProvider, facebook_capabilities
from app.providers.metadata import NoopInspector
from app.providers.registry import ProviderRegistry
from app.providers.youtube import YouTubeProvider, youtube_capabilities
from app.providers.ytdlp import YtDlpAcquisitionAdapter


class FakeInspector:
    def __init__(self, payload: dict[str, Any] | None = None) -> None:
        self.payload = payload or {
            "title": "Sample title",
            "author_name": "Sample author",
            "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        }

    async def fetch(self, normalized: Any) -> dict[str, Any]:
        return self.payload


class FakeProcessingAdapter(ProcessingAdapter):
    name = "fake_processor"
    supported_operations = frozenset({Operation.CONVERT, Operation.MERGE, Operation.AV_MERGE})
    allowed_formats = frozenset({"mp4", "mp3"})
    max_inputs = 8

    async def process(self, request: ProcessingRequest) -> ProcessingResult:
        request.output_dir.mkdir(parents=True, exist_ok=True)
        output = request.output_dir / f"{request.job_id}.{request.target_format}"
        output.write_bytes(b"processed-media")
        return ProcessingResult(
            output_path=output,
            output_name=output.name,
            bytes_written=output.stat().st_size,
        )


class FakeSingleFileAcquisitionAdapter(StreamAcquisitionAdapter):
    name = "fake_single_file"
    enabled = True
    operation = "convert"

    async def list_candidates(self, url: str) -> list[StreamCandidate]:
        return [
            StreamCandidate(
                "hd",
                "video",
                "mp4",
                "h264",
                1280,
                720,
                2000,
                30,
                label="720p H264",
                has_audio=True,
            )
        ]

    async def download_candidate(
        self,
        candidate: StreamCandidate,
        destination: Path,
        *,
        url: str | None = None,
    ) -> Path:
        destination.write_bytes(b"facebook-stream-bytes")
        return destination

    async def acquire(
        self,
        url: str,
        guard: URLGuard,
        allowed_hosts: frozenset[str],
        quality: str | None,
        destination_factory,
        *,
        format_id: str | None = None,
    ) -> StreamAcquisitionResult:
        guard.validate_candidate(url, allowed_hosts)
        candidates = await self.list_candidates(url)
        candidate = candidates[0]
        if format_id is not None:
            candidate = next(
                (item for item in candidates if item.identifier == format_id), candidates[0]
            )
        path = await self.download_candidate(
            candidate,
            destination_factory("video", candidate.container),
            url=url,
        )
        return StreamAcquisitionResult(
            inputs=(path,),
            roles=("video",),
            cleanup_paths=(path,),
            operation=self.operation,
        )


@pytest.fixture
def make_settings(tmp_path: Path):
    def factory(**overrides: Any) -> Settings:
        values: dict[str, Any] = {
            "database_url": f"sqlite:///{tmp_path / 'vidmax-test.db'}",
            "storage_dir": tmp_path / "storage",
            "enable_local_uploads": True,
            "enable_metadata_inspection": True,
            "enable_facebook_metadata": True,
            "facebook_access_token": None,
            "max_upload_bytes": 1024 * 1024,
            "max_output_bytes": 1024 * 1024,
        }
        values.update(overrides)
        return Settings(**values)

    return factory


@pytest.fixture
def guard() -> URLGuard:
    return URLGuard()


@pytest.fixture
def make_registry(guard: URLGuard):
    def factory(
        *,
        facebook_token: bool = True,
        youtube_download: bool = False,
        youtube_acquisition: PytubefixAcquisitionAdapter | None = None,
        facebook_download: bool = False,
        facebook_acquisition: StreamAcquisitionAdapter | None = None,
    ) -> ProviderRegistry:
        acquisition = youtube_acquisition or PytubefixAcquisitionAdapter(enabled=youtube_download)
        youtube = YouTubeProvider(
            guard,
            FakeInspector(),
            youtube_capabilities(
                metadata_enabled=True,
                acquisition_enabled=youtube_download,
            ),
            acquisition=acquisition if youtube_download or youtube_acquisition else None,
        )
        facebook_inspector = (
            FakeInspector()
            if facebook_token
            else NoopInspector("Facebook metadata inspection is not configured")
        )
        fb_acquisition = facebook_acquisition or YtDlpAcquisitionAdapter(
            enabled=facebook_download
        )
        facebook = FacebookProvider(
            guard,
            facebook_inspector,
            facebook_capabilities(
                metadata_enabled=True,
                oauth_configured=facebook_token,
                download_enabled=facebook_download,
            ),
            acquisition=fb_acquisition if facebook_download or facebook_acquisition else None,
        )
        return ProviderRegistry(guard, [youtube, facebook])

    return factory


@pytest.fixture
def make_app(make_settings, make_registry):
    def factory(**overrides: Any):
        registry = overrides.pop("registry", make_registry())
        processor = overrides.pop("processor", FakeProcessingAdapter())
        settings = make_settings(**overrides)
        return create_app(settings, registry=registry, processor=processor)

    return factory


@pytest.fixture
def media_tools():
    ffmpeg = os.environ.get("VIDMAX_TEST_FFMPEG") or shutil.which("ffmpeg")
    ffprobe = os.environ.get("VIDMAX_TEST_FFPROBE") or shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        try:
            import static_ffmpeg

            static_ffmpeg.add_paths()
            ffmpeg = ffmpeg or shutil.which("ffmpeg")
            ffprobe = ffprobe or shutil.which("ffprobe")
        except ImportError:
            pass
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg and FFprobe are required for real media tests")
    return ffmpeg, ffprobe


@pytest.fixture
def make_real_app(make_settings, make_registry, media_tools):
    ffmpeg, ffprobe = media_tools

    def factory(**overrides: Any):
        settings_values = {
            "ffmpeg_path": ffmpeg,
            "ffprobe_path": ffprobe,
            "media_min_bytes": 128,
            "max_output_bytes": 16 * 1024 * 1024,
            "processing_timeout_seconds": 60,
            "ffprobe_timeout_seconds": 30,
        }
        settings_values.update(overrides)
        return create_app(make_settings(**settings_values), registry=make_registry())

    return factory


@pytest.fixture
def app(make_app):
    return make_app()


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
