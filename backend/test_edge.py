import runpy
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import Request, Response
from fastapi.testclient import TestClient

import catalog
import edge
import snapshot

ORIGIN = "https://pricescout.example.org"


@pytest.fixture
def public(tmp_path, monkeypatch):
    monkeypatch.setenv("PRICESCOUT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.setattr(edge, "limits", edge.Limits())
    monkeypatch.setattr(catalog, "DATA", tmp_path)
    namespace = runpy.run_path(str(Path(__file__).with_name("main.py")))
    file = tmp_path / "dk.gz"
    snapshot.publish(file, {"items": [{"price": 900}]})
    with TestClient(
        namespace["app"],
        base_url=ORIGIN,
        headers={"CF-Connecting-IP": "192.0.2.1"},
        client=("127.0.0.1", 10000),
    ) as client:
        yield client, file


def test_public_waits_for_first_import(public):
    client, file = public
    file.rename(file.with_suffix(".pending"))
    result = client.get("/api/v1/info")
    assert result.status_code == 503
    assert result.headers["cache-control"] == "no-store"
    assert result.headers["retry-after"] == "300"


def test_public_release(public):
    client, file = public
    manifest = client.get("/api/v1/info")
    assert manifest.status_code == 200
    assert "max-age=" in manifest.headers["cloudflare-cdn-cache-control"]
    first = manifest.json()
    assert first["shareOrigin"] == ORIGIN
    result = client.get(first["catalog"])
    assert result.headers["cache-control"] == edge.IMMUTABLE
    assert result.json()["items"][0]["price"] == 900
    assert (
        client.get(
            "/api/v1/catalog?compact=true",
            headers={"If-None-Match": first["catalogueETag"]},
        ).status_code
        == 304
    )
    snapshot.publish(file, {"items": [{"price": 1200}]})
    second = client.get("/api/v1/catalog/manifest").json()
    assert first["catalog"] != second["catalog"]
    assert client.get(second["catalog"]).json()["items"][0]["price"] == 1200
    assert client.get(first["catalog"]).content == result.content
    assert client.get("/catalog/dk/missing.json").headers["cache-control"] == "no-store"


def test_public_guards(public):
    client, _ = public
    assert (
        client.get("/api/v1/info", headers={"host": "other.example.org"}).status_code
        == 403
    )
    assert (
        client.get("/api/v1/info", headers={"cf-connecting-ip": "bad"}).status_code
        == 403
    )
    url = "/api/v1/checks"
    assert (
        client.post(
            url, json={}, headers={"origin": "https://other.example.org"}
        ).status_code
        == 403
    )
    assert client.post(url, json={"x": "a" * 65536}).status_code == 413
    for _ in range(10):
        response = client.post(url, json={}, headers={"origin": ORIGIN})
        assert response.status_code == 422
        assert response.headers["cache-control"] == "no-store"
    blocked = client.post(url, json={})
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    assert (
        client.post(url, json={}, headers={"cf-connecting-ip": "192.0.2.2"}).status_code
        == 422
    )


def test_cache_safety():
    def headers(path, method="GET", status=200):
        response = Response(status_code=status)
        edge.cache(
            Request({"type": "http", "path": path, "method": method, "headers": []}),
            response,
            datetime(2026, 12, 28, 23, 59, 48, tzinfo=edge.ZONE),
        )
        return response.headers

    for path in ["/api/v1/items/id/history", "/api/v1/deals", "/"]:
        assert "max-age=12," in headers(path)["cloudflare-cdn-cache-control"]
    for result in [
        headers("/api/v1/search"),
        headers("/api/v1/baskets/plan", "POST"),
        headers("/api/v1/deals", status=500),
    ]:
        assert result["cache-control"] == "no-store"
        assert "cloudflare-cdn-cache-control" not in result
    assert headers("/api/v1/photos/id")["cache-control"].startswith("private")
    assert headers("/_app/immutable/x.js")["cache-control"] == edge.IMMUTABLE
    with pytest.raises(ValueError):
        edge.public_origin("http://insecure.example.org")


def test_purge_opt_in(tmp_path, monkeypatch, caplog):
    sent = []

    def post(url, **kwargs):
        sent.append((url, kwargs))
        raise edge.httpx.ConnectError("unavailable")

    monkeypatch.setattr(edge.httpx, "post", post)
    path = tmp_path / "dk.gz"
    snapshot.publish(path, {"items": []})
    monkeypatch.delenv("PRICESCOUT_PURGE_ORIGIN", raising=False)
    edge.after_publish(path)
    assert not sent
    token = tmp_path / "key"
    token.write_text("test-only")
    monkeypatch.setenv("PRICESCOUT_PURGE_ORIGIN", ORIGIN)
    monkeypatch.setenv("PRICESCOUT_ZONE_ID", "a" * 32)
    monkeypatch.setenv("PRICESCOUT_PURGE_TOKEN_FILE", str(token))
    edge.after_publish(path)
    [(url, options)] = sent
    assert url.startswith("https://api.cloudflare.com/")
    assert list(options["json"]) == ["files"]
    assert ORIGIN + "/api/v1/info" in options["json"]["files"]
    assert "purge failed" in caplog.text and "test-only" not in caplog.text


def test_receipt_worker_has_its_own_wasm_policy(public):
    client, _ = public
    policy = "content-security-policy"
    worker = client.get("/receipt-ocr/worker.min.js").headers[policy]
    assert "'wasm-unsafe-eval'" in worker and "connect-src 'self'" in worker
    assert "'unsafe-eval'" not in worker
    for path in ("/", "/worker.js", "/docs"):
        assert "'wasm-unsafe-eval'" not in client.get(path).headers[policy]
