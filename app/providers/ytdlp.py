import asyncio
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.errors import (
    DownloadNotAuthorizedError,
    MediaToolUnavailableError,
    MetadataUnavailableError,
    ProcessingError,
)
from app.core.logging import get_logger
from app.core.urls import URLGuard
from app.processing.streams import StreamCandidate, parse_quality
from app.providers.acquisition import (
    DestinationFactory,
    StreamAcquisitionAdapter,
    StreamAcquisitionResult,
)

_LOGGER = get_logger(__name__)
_FORMAT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_DEFAULT_MAX_BYTES = 500 * 1024 * 1024
YdlFactory = Callable[[dict[str, Any]], Any]


@dataclass(frozen=True)
class YtDlpMetadata:
    title: str | None
    author: str | None
    thumbnail_url: str | None
    duration_seconds: int | None


class YtDlpAcquisitionAdapter(StreamAcquisitionAdapter):
    name = "yt-dlp"
    operation = "convert"

    def __init__(
        self,
        *,
        enabled: bool = False,
        download_timeout_seconds: int = 120,
        max_download_bytes: int = _DEFAULT_MAX_BYTES,
        ydl_factory: YdlFactory | None = None,
    ) -> None:
        self.enabled = enabled
        self.download_timeout_seconds = download_timeout_seconds
        self.max_download_bytes = max_download_bytes
        self._ydl_factory = ydl_factory
        self._cache: dict[str, dict[str, Any]] = {}

    async def list_candidates(self, url: str) -> list[StreamCandidate]:
        info = await self._extract_info(url)
        candidates: list[StreamCandidate] = []
        for raw in info.get("formats") or []:
            if not isinstance(raw, dict):
                continue
            candidate = self._to_candidate(raw)
            if candidate is not None:
                candidates.append(candidate)
        return candidates

    async def metadata(self, url: str) -> YtDlpMetadata:
        info = await self._extract_info(url)
        duration = info.get("duration")
        return YtDlpMetadata(
            title=self._optional_text(info.get("title")),
            author=self._optional_text(
                info.get("uploader") or info.get("channel") or info.get("creator")
            ),
            thumbnail_url=self._optional_text(info.get("thumbnail")),
            duration_seconds=duration if isinstance(duration, int) and duration >= 0 else None,
        )

    async def download_candidate(
        self,
        candidate: StreamCandidate,
        destination: Path,
        *,
        url: str | None = None,
    ) -> Path:
        if not self.enabled:
            raise DownloadNotAuthorizedError()
        if not _FORMAT_ID_RE.fullmatch(candidate.identifier):
            raise ProcessingError("The selected Facebook format is invalid")
        if not url:
            raise ProcessingError("The Facebook source URL is required")
        destination.parent.mkdir(parents=True, exist_ok=True)
        expression = (
            candidate.identifier
            if candidate.has_audio
            else f"{candidate.identifier}+bestaudio/best"
        )
        options: dict[str, Any] = {
            "format": expression,
            "merge_output_format": "mp4",
            "outtmpl": {"default": str(destination.parent / f"{destination.stem}.%(ext)s")},
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "overwrites": False,
            "max_filesize": self.max_download_bytes,
            "socket_timeout": min(self.download_timeout_seconds, 60),
            "retries": 2,
        }
        try:
            ydl = self._make_ydl(options)
            result = await asyncio.wait_for(
                asyncio.to_thread(ydl.extract_info, url, download=True),
                timeout=self.download_timeout_seconds,
            )
        except TimeoutError as exc:
            raise ProcessingError("Facebook download timed out") from exc
        except MediaToolUnavailableError:
            raise
        except Exception as exc:
            raise ProcessingError("Facebook stream download failed") from exc
        path = self._locate_output(destination, result)
        if not path.is_file():
            raise ProcessingError("Facebook download did not produce a file")
        if path.stat().st_size > self.max_download_bytes:
            path.unlink(missing_ok=True)
            raise ProcessingError("Facebook download exceeds the configured size limit")
        _LOGGER.info(
            "Facebook stream acquired",
            extra={"adapter": self.name, "format_id": candidate.identifier},
        )
        return path

    async def acquire(
        self,
        url: str,
        guard: URLGuard,
        allowed_hosts: frozenset[str],
        quality: str | None,
        destination_factory: DestinationFactory,
        *,
        format_id: str | None = None,
    ) -> StreamAcquisitionResult:
        if not self.enabled:
            raise DownloadNotAuthorizedError()
        guard.validate_candidate(url, allowed_hosts)
        candidate = self._select(await self.list_candidates(url), quality, format_id)
        path = await self.download_candidate(
            candidate,
            destination_factory("video", candidate.container or "mp4"),
            url=url,
        )
        return StreamAcquisitionResult(
            inputs=(path,),
            roles=("video",),
            cleanup_paths=(path,),
            operation=self.operation,
        )

    async def _extract_info(self, url: str) -> dict[str, Any]:
        if not self.enabled:
            raise DownloadNotAuthorizedError()
        cached = self._cache.get(url)
        if cached is not None:
            return cached
        options: dict[str, Any] = {
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "skip_download": True,
            "socket_timeout": min(self.download_timeout_seconds, 60),
            "cachedir": False,
        }
        try:
            ydl = self._make_ydl(options)
            info = await asyncio.wait_for(
                asyncio.to_thread(ydl.extract_info, url, download=False),
                timeout=self.download_timeout_seconds,
            )
        except TimeoutError as exc:
            raise MetadataUnavailableError("Facebook video information timed out") from exc
        except MediaToolUnavailableError:
            raise
        except Exception as exc:
            raise MetadataUnavailableError(
                "Facebook video information is temporarily unavailable"
            ) from exc
        if not isinstance(info, dict):
            raise MetadataUnavailableError("Facebook returned an unexpected video payload")
        entries = info.get("entries")
        if entries and not info.get("formats"):
            first = next((entry for entry in entries if isinstance(entry, dict)), None)
            if first is None:
                raise MetadataUnavailableError("Facebook returned no playable video")
            info = first
        self._cache[url] = info
        return info

    def _make_ydl(self, options: dict[str, Any]) -> Any:
        if self._ydl_factory is not None:
            return self._ydl_factory(options)
        try:
            from yt_dlp import YoutubeDL
        except ImportError as exc:
            raise MediaToolUnavailableError("yt-dlp is not installed") from exc
        return YoutubeDL(options)

    def _locate_output(self, destination: Path, result: object) -> Path:
        if isinstance(result, dict):
            requested = result.get("requested_downloads")
            if isinstance(requested, list):
                for entry in requested:
                    if isinstance(entry, dict):
                        candidate = entry.get("filepath") or entry.get("_filename")
                        if isinstance(candidate, str):
                            path = Path(candidate).resolve()
                            if path.is_relative_to(destination.parent.resolve()) and path.is_file():
                                return path
        prefix = f"{destination.stem}."
        matches = [
            candidate
            for candidate in destination.parent.glob(f"{destination.stem}.*")
            if candidate.is_file() and not candidate.name.endswith((".part", ".ytdl"))
        ]
        if matches:
            return max(matches, key=lambda item: item.stat().st_size)
        expected = destination.parent / prefix
        return expected

    def _select(
        self,
        candidates: list[StreamCandidate],
        quality: str | None,
        format_id: str | None,
    ) -> StreamCandidate:
        videos = [candidate for candidate in candidates if candidate.kind == "video"]
        if not videos:
            raise ProcessingError("No downloadable Facebook video format is available")
        if format_id is not None:
            if not _FORMAT_ID_RE.fullmatch(format_id):
                raise ProcessingError("The selected Facebook format is invalid")
            matches = [candidate for candidate in videos if candidate.identifier == format_id]
            if not matches:
                raise ProcessingError("The selected Facebook format is not available")
            return matches[0]
        _, target_height = parse_quality(quality)
        if target_height is not None:
            eligible = [candidate for candidate in videos if (candidate.height or 0) <= target_height]
            if not eligible:
                raise ProcessingError(
                    f"No Facebook video stream is available at or below {target_height}p"
                )
            videos = eligible
        return max(videos, key=_video_score)

    @classmethod
    def _to_candidate(cls, raw: dict[str, Any]) -> StreamCandidate | None:
        vcodec = _normalize_codec(raw.get("vcodec"))
        if vcodec == "none":
            return None
        identifier = str(raw.get("format_id") or raw.get("format") or "").strip()
        if not _FORMAT_ID_RE.fullmatch(identifier):
            return None
        acodec = _normalize_codec(raw.get("acodec"))
        has_audio = acodec not in {"", "none"}
        container = str(raw.get("ext") or "mp4").strip().lower() or "mp4"
        height = _as_int(raw.get("height"))
        width = _as_int(raw.get("width"))
        fps = _as_float(raw.get("fps"))
        tbr = _as_float(raw.get("tbr"))
        size = _as_int(raw.get("filesize")) or _as_int(raw.get("filesize_approx"))
        label = f"{height}p {vcodec.upper()}" if height else vcodec.upper() or identifier
        if has_audio:
            label += " · with audio"
        return StreamCandidate(
            identifier=identifier,
            kind="video",
            container=container,
            codec=vcodec,
            width=width,
            height=height,
            bitrate_kbps=round(tbr) if tbr else None,
            fps=fps,
            filesize_bytes=size if size and size > 0 else None,
            label=label,
            has_audio=has_audio,
        )

    @staticmethod
    def _optional_text(value: object) -> str | None:
        if isinstance(value, str) and value.strip():
            return value.strip()[:500]
        return None


def _video_score(candidate: StreamCandidate) -> tuple[int, int, int, int]:
    return (
        candidate.height or 0,
        1 if candidate.has_audio else 0,
        int(candidate.fps or 0),
        candidate.bitrate_kbps or 0,
    )


def _normalize_codec(value: object) -> str:
    return str(value or "none").split(",", 1)[0].split(".", 1)[0].strip().lower()


def _as_int(value: object) -> int | None:
    try:
        parsed = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _as_float(value: object) -> float | None:
    try:
        parsed = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None
