import os
import runpy
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pricescout_collectors import HtmlOffers
from pricescout_collectors.plugins import cache_for, registry, validate

import access
import catalog
import edge
import snapshot
import user_cli
import visibility

ORIGIN = "https://pricescout.example.org"


def test_replacement_is_explicit(tmp_path, monkeypatch):
    plugin = tmp_path / "replacement.py"
    plugin.write_text("""from dataclasses import replace
from pricescout_collectors import COLLECTORS
PRICESCOUT_API=1
COLLECTORS={"dk.abc":replace(COLLECTORS["dk.abc"],label="Custom")}
""")
    config = tmp_path / "collectors.toml"
    config.write_text(
        '[collectors."dk.abc"]\nreplace=true\n[collectors."dk.kvickly"]\ndisabled=true'
    )
    rules = visibility.policy(tmp_path)
    monkeypatch.delenv("PRICESCOUT_COLLECTOR_PATHS", raising=False)
    with pytest.raises(ValueError, match="Missing replacements"):
        registry(rules=rules)
    monkeypatch.setenv("PRICESCOUT_COLLECTOR_PATHS", str(plugin))
    with pytest.raises(ValueError, match="duplicate collectors"):
        registry()
    sources = registry(rules=rules)
    assert "dk.kvickly" not in sources
    assert sources["dk.abc"].label == "Custom"

    day = date(2026, 12, 30)
    assert isinstance(sources["dk.abc"], HtmlOffers)
    fixture = Path(__file__).parent / "packages/collectors/tests/fixtures/abc.html"
    rows = sources["dk.abc"].parse(
        fixture.read_text().replace("Eksempelkaffe", "Smart TV"), day
    )
    assert validate(sources["dk.abc"], rows, day)[0].domain is None
    assert cache_for(sources["dk.abc"], tmp_path) == tmp_path / "plugins/dk.abc"
    monkeypatch.setenv("PRICESCOUT_COLLECTOR_PATHS", os.pathsep.join([str(plugin)] * 2))
    with pytest.raises(ValueError, match="duplicate collectors"):
        registry(rules=rules)


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr("paths.ROOT", tmp_path)
    page = tmp_path / "frontend/build/index.html"
    page.parent.mkdir(parents=True)
    page.write_text("<html><head></head><body></body></html>")
    monkeypatch.setenv("PRICESCOUT_PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.setattr(catalog, "DATA", tmp_path)
    monkeypatch.setattr(edge, "limits", edge.Limits())
    monkeypatch.setattr(access, "_sessions", {})
    access._attempts.clear()
    namespace = runpy.run_path(str(Path(__file__).with_name("main.py")))
    file = tmp_path / "dk.gz"
    day = catalog.today().isoformat()

    def row(shop):
        return {
            "id": shop,
            "store": shop,
            "name": shop + " Milk",
            "price": 900,
            "qty": 1,
            "unit": "l",
            "codes": [],
            "sourceDay": day,
            "h": [[day.replace("-", ""), 900]],
        }

    snapshot.publish(
        file,
        {
            "items": [row("open")],
            "stores": {"open": "Open"},
            "day": day,
            "dates": {"open": day},
        },
    )
    (tmp_path / "collectors.toml").write_text(
        '[collectors."dk.secret"]\ngroups=["family","staff"]\n[collectors."dk.friend"]\ngroups=["friends"]'
    )
    visibility.publish(
        file,
        visibility.policy(tmp_path),
        {
            "dk." + shop: {"label": shop, "items": [row(shop)]}
            for shop in ("secret", "friend")
        },
    )
    digest = access.password_hash("correct")
    (tmp_path / "users.toml").write_text(
        f'[users.alice]\ngroups=["family"]\npassword_hash="{digest}"'
    )
    with TestClient(
        namespace["app"],
        base_url=ORIGIN,
        headers={"CF-Connecting-IP": "192.0.2.1"},
        client=("127.0.0.1", 10000),
    ) as client:
        yield client


def test_access_partition(site, tmp_path):
    url = "/api/v1/catalog"
    info = "/api/v1/info"
    public = site.get(info).json()
    payload = {"username": "alice", "password": "correct"}
    assert site.post("/login", json={**payload, "password": "bad"}).status_code == 401
    result = site.post("/login", json=payload)
    assert "no-store" in result.headers["cache-control"]
    headers = {"Authorization": "Bearer " + result.json()["access_token"]}
    manifest = site.get(info, headers=headers)
    assert "cloudflare-cdn-cache-control" not in manifest.headers
    private = manifest.json()
    assert private["catalog"] == url + "?compact=true"
    assert site.get(public["catalog"]).headers["X-PriceScout-Catalogue"] == "public"
    for path in [url, private["catalog"], "/api/v1/search?q=milk", "/api/v1/stores"]:
        response = site.get(path, headers=headers)
        assert response.status_code == 200
        assert "secret" in response.text and "friend" not in response.text
        assert "no-store" in response.headers["cache-control"]
        assert "X-PriceScout-Catalogue" not in response.headers
        assert "secret" not in site.get(path).text
    assert "secret" not in site.get(public["catalog"], headers=headers).text
    assert site.get("/api/v1/items/secret").status_code == 404
    assert site.get("/api/v1/items/secret", headers=headers).status_code == 200
    users = tmp_path / "users.toml"
    user_cli.main(["set-groups", "alice", "--group", "friends"], users)
    changed = site.get(
        private["catalog"],
        headers={**headers, "If-None-Match": private["catalogueETag"]},
    )
    assert "secret" not in changed.text and "friend" in changed.text
    assert site.post("/logout", headers=headers, json={}).status_code == 204
    assert site.get(url, headers=headers).status_code == 401


def test_form_and_policy_changes(site, tmp_path):
    assert site.get("/login").headers["referrer-policy"] == "same-origin"
    result = site.post(
        "/login",
        headers={"Origin": ORIGIN},
        data={"username": "alice", "password": "correct"},
        follow_redirects=False,
    )
    assert result.status_code == 303
    assert (
        "HttpOnly" in result.headers["set-cookie"]
        and "Secure" in result.headers["set-cookie"]
    )
    assert "secret" in site.get("/api/v1/catalog").text
    assert (
        site.get(
            "/api/v1/catalog", headers={"Authorization": "Bearer invalid"}
        ).status_code
        == 401
    )
    assert (
        site.post(
            "/logout", headers={"Origin": "https://other.example.org"}, json={}
        ).status_code
        == 403
    )
    site.post(
        "/logout",
        headers={"Origin": ORIGIN},
        data={"out": "yes"},
        follow_redirects=False,
    )
    assert "secret" not in site.get("/api/v1/catalog").text
    for value in ("groups=[]", 'group=["staff"]', "disabled=true"):
        (tmp_path / "collectors.toml").write_text('[collectors."dk.secret"]\n' + value)
        assert site.get("/api/v1/catalog").status_code == 503


def test_private_import_is_separate(tmp_path, monkeypatch):
    examples = Path(__file__).parent / "packages/collectors/examples"
    monkeypatch.setattr(catalog, "DATA", tmp_path)
    monkeypatch.setenv("PRICESCOUT_COLLECTOR_PATHS", str(examples / "local_shop.py"))
    sources = registry()
    cache = cache_for(sources["dk.localshop"], tmp_path)
    cache.mkdir(parents=True)
    (cache / "localshop.html").write_bytes((examples / "local_shop.html").read_bytes())
    selection = catalog.collector_selection(sources)
    rules = {"dk.localshop": {"groups": ["staff"]}}
    selected, restricted = catalog.partition_collectors(
        sources, selection, rules, catalog.today().isoformat()
    )
    assert {c.id for c in selected} == set(catalog.COLLECTORS)
    assert restricted["dk.localshop"]["items"][0]["price"] == 1995


def test_external_policy_fails_closed(tmp_path, monkeypatch):
    external = tmp_path / "rules.toml"
    monkeypatch.setenv("PRICESCOUT_POLICY_FILE", str(external))
    with pytest.raises(FileNotFoundError):
        visibility.policy(tmp_path)
    external.write_text('[collectors."dk.abc"]\ngroups=["family"]')
    assert visibility.policy(tmp_path) == {"dk.abc": {"groups": ["family"]}}
    (tmp_path / "collectors.toml").write_text('[collectors."dk.other"]\ndisabled=true')
    with pytest.raises(ValueError, match="Choose either"):
        visibility.policy(tmp_path)


@pytest.fixture
def mcp_enabled(monkeypatch):
    pytest.importorskip("mcp")
    monkeypatch.setenv("PRICESCOUT_MCP", "1")


def test_remote_mcp(mcp_enabled, site, monkeypatch):
    headers = {"Accept": "application/json, text/event-stream"}

    def rpc(method, params, **extra):
        response = site.post(
            "/mcp",
            headers={**headers, **extra},
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        )
        assert "no-store" in response.headers["cache-control"]
        return response

    tools = rpc("tools/list", {}).json()["result"]["tools"]
    assert all(t["annotations"]["readOnlyHint"] for t in tools)
    assert "search_prices" in {t["name"] for t in tools}
    search = {"name": "search_prices", "arguments": {"q": "open"}}
    token = site.post(
        "/login", json={"username": "alice", "password": "correct"}
    ).json()["access_token"]
    monkeypatch.setenv("PRICESCOUT_TOKEN", token)
    site.cookies.set(access.COOKIE, token)
    private = rpc(
        "tools/call",
        {"name": "list_stores", "arguments": {}},
        Authorization="Bearer " + token,
    )
    assert "secret" in private.text and "friend" not in private.text
    assert "secret" not in rpc("tools/call", {"name": "list_stores"}).text
    coverage = rpc("tools/call", {"name": "source_coverage"}).json()["result"][
        "structuredContent"
    ]
    assert coverage["freshness"] == {"freshDays": 3, "visibleDays": 7}
    assert [r["store"] for r in coverage["stores"]] == ["open"]
    result = rpc("tools/call", search).json()["result"]["structuredContent"]
    assert [i["id"] for i in result["items"]] == ["open"]
    assert result["items"][0]["product_url"].startswith(ORIGIN)
    assert rpc("tools/call", search, Authorization="Bearer bad").status_code == 401
    assert rpc("tools/list", {}, Origin="https://other.example").status_code == 403
    assert rpc("tools/list", {"x": "x" * 65536}).status_code == 413
    assert site.get("/mcp").status_code == 405
    for _ in range(60):
        if site.get("/mcp").status_code == 429:
            break
    assert rpc("tools/list", {}).status_code == 429


def test_social_metadata_uses_only_public_data(site):
    from types import SimpleNamespace

    import social

    token = site.post(
        "/login", json={"username": "alice", "password": "correct"}
    ).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    public = site.get("/?item=open&q=private-query", headers=headers).text
    assert 'property="og:title" content="open Milk · Open | PriceScout"' in public
    assert f'property="og:url" content="{ORIGIN}/?item=open"' in public
    assert "private-query" not in public
    assert 'name="twitter:card" content="summary_large_image"' in public
    private = site.get("/?item=secret", headers=headers).text
    assert "secret" not in private
    assert 'property="og:locale" content="en_GB"' in private
    assert "PriceScout · Compare prices for everyday goods" in private
    assert "Search and compare prices for everyday goods across stores." in private
    assert "Denmark" not in private and "Danish" not in private
    assert f'property="og:image" content="{ORIGIN}/social.png?v=4"' in private
    market = SimpleNamespace(products={"one": [{"name": 'Milk"><script>'}]})
    product = social.metadata(ORIGIN, {"product": "one"}, lambda: market)
    assert "Milk&quot;&gt;&lt;script&gt;" in product
    assert ORIGIN + "/?product=one" in product
