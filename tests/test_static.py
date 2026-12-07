from pathlib import Path

from fastapi.testclient import TestClient


def test_built_frontend_is_served_without_shadowing_api(make_app, tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (dist / "index.html").write_text("<html><body>VidMax UI</body></html>", encoding="utf-8")
    (assets / "app.js").write_text("console.log('vidmax')", encoding="utf-8")

    app = make_app(frontend_dist_dir=dist)
    with TestClient(app) as client:
        index = client.get("/")
        assert index.status_code == 200
        assert "VidMax UI" in index.text

        asset = client.get("/assets/app.js")
        assert asset.status_code == 200
        assert "vidmax" in asset.text

        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
