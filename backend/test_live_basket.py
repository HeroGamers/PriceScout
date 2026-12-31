import pytest
from fastapi.testclient import TestClient

import main
import sync_store
from market import Market

URL = "/api/v1/baskets/live"
HEADERS = {"X-PriceScout-Token": "b" * 64}
CREATION = {"action": "create", "items": {"netto-a": {"count": 2, "done": False}}}


@pytest.fixture
def client(tmp_path, monkeypatch):
    stamp = "2026-12-31"
    monkeypatch.setattr(sync_store, "DATABASE", tmp_path / "private" / "db.sqlite")
    market = Market(
        {
            "stores": {"netto": "Netto"},
            "items": [
                {
                    "id": "netto-a",
                    "name": "Tomato",
                    "price": 150,
                    "qty": 500,
                    "unit": "g",
                    "store": "netto",
                    "limit": 3,
                    "codes": [],
                }
            ],
            "dates": {"netto": stamp},
            "day": stamp,
        }
    )
    monkeypatch.setattr(main, "current", lambda: market)
    return TestClient(main.app, headers=HEADERS)


def test_live_sharing_is_opt_in_public_and_revision_checked(client):
    response = client.post(URL, json=CREATION)
    assert (
        response.status_code == 200 and "no-store" in response.headers["cache-control"]
    )
    owner = response.json()["owner"]
    assert owner and "Tomato" not in response.text
    assert client.post(URL, json=CREATION).status_code == 409
    assert (
        client.post(
            URL, headers={"X-PriceScout-Token": "c" * 64}, json={"action": "read"}
        ).status_code
        == 404
    )
    assert (
        client.post(URL, headers={"X-PriceScout-Token": ""}, json=CREATION).status_code
        == 403
    )
    assert (
        client.post(
            URL, headers={"Origin": "https://other.invalid"}, json=CREATION
        ).status_code
        == 403
    )
    read = client.post(URL, json={"action": "read"}).json()
    assert "owner" not in read and read["items"] == CREATION["items"]
    edit = {
        "action": "change",
        "items": {"netto-a": {"count": 1, "done": True}},
        "revision": read["revision"],
    }
    assert client.post(URL, json=edit).json()["revision"] == 2
    assert client.post(URL, json={**edit, "items": {}}).status_code == 409
    assert client.post(URL, json={"action": "read"}).json()["items"] == edit["items"]
    assert (
        client.post(URL, json={"action": "delete", "owner": "0" * 64}).status_code
        == 403
    )
    assert (
        client.post(URL, json={"action": "delete", "owner": owner}).status_code == 200
    )
    assert client.post(URL, json={"action": "read"}).status_code == 404


@pytest.mark.parametrize(
    "entries",
    [
        {"netto-a": {"count": 4}},
        {"netto-a": {"count": 0}},
        {"netto-a": {"count": 1.1}},
        {"netto-a": {"count": True}},
        {"netto-a": {"count": 1, "name": "private"}},
        {"private": {"count": 1}},
        {"__proto__": {"count": 1}},
        {str(i): {"count": 1} for i in range(101)},
    ],
)
def test_rejects_nonpublic_or_unusable_lines(client, entries):
    result = client.post(URL, json={**CREATION, "items": entries})
    assert result.status_code == 422 and "private" not in result.text


def test_private_catalogue_and_expiry(client, monkeypatch):
    client.post(URL, json=CREATION)
    with sync_store.session() as db:
        row = db.execute("SELECT * FROM shopping_lists").fetchone()
        assert "b" * 64 not in str(dict(row))
        db.execute("UPDATE shopping_lists SET expires=0")
    assert client.post(URL, json={"action": "read"}).status_code == 404
    sync_store.purge_expired()
    with sync_store.session() as db:
        assert not db.execute("SELECT * FROM shopping_lists").fetchone()
    monkeypatch.setattr(main.visibility, "allowed", lambda *a: (1, ("private",)))
    assert client.post(URL, json=CREATION).status_code == 403
