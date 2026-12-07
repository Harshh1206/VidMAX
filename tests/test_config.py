from pathlib import Path

from app.config import Settings


def test_frontend_dist_dir_maps_from_environment(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("VIDMAX_FRONTEND_DIST_DIR", str(tmp_path))

    settings = Settings()

    assert settings.frontend_dist_dir == tmp_path


def test_blank_frontend_dist_dir_disables_static_serving(monkeypatch) -> None:
    monkeypatch.setenv("VIDMAX_FRONTEND_DIST_DIR", "")

    settings = Settings()

    assert settings.frontend_dist_dir is None


def test_youtube_download_settings_map_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("VIDMAX_ENABLE_YOUTUBE_PYTUBEFIX_DOWNLOAD", "true")
    monkeypatch.setenv("VIDMAX_YOUTUBE_DOWNLOAD_TIMEOUT_SECONDS", "45")
    monkeypatch.setenv("VIDMAX_YOUTUBE_DOWNLOAD_MAX_RETRIES", "1")

    settings = Settings()

    assert settings.enable_youtube_pytubefix_download is True
    assert settings.youtube_download_timeout_seconds == 45
    assert settings.youtube_download_max_retries == 1


def test_facebook_download_settings_map_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("VIDMAX_ENABLE_FACEBOOK_YTDLP_DOWNLOAD", "true")
    monkeypatch.setenv("VIDMAX_FACEBOOK_DOWNLOAD_TIMEOUT_SECONDS", "90")
    monkeypatch.setenv("VIDMAX_FACEBOOK_DOWNLOAD_MAX_BYTES", "123456")

    settings = Settings()

    assert settings.enable_facebook_ytdlp_download is True
    assert settings.facebook_download_timeout_seconds == 90
    assert settings.facebook_download_max_bytes == 123456
