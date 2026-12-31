import json
import os
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import main
import notifications
import snapshot
import sync_store
from market import Market

DEVICE = "1" * 64
DAY = "2026-12-31"
ROW = {
    "store": "netto",
    "name": "Test",
    "qty": 1000,
    "unit": "g",
    "codes": ["5701234567899"],
    "id": "netto-a",
    "price": 1500,
}
DATA = {
    "stores": {"netto": "Netto"},
    "items": [ROW],
    "upcoming": [],
    "dates": {"netto": DAY},
    "day": DAY,
}
PAYLOAD = {
    "subscription": {
        "endpoint": "https://fcm.googleapis.com/fcm/send/" + "a" * 32,
        "keys": {"auth": "A" * 22, "p256dh": "BA" + "A" * 85},
    },
    "preferences": {
        "language": "da",
        "stores": ["netto"],
        "targets": {"netto-a": 1000},
        "rules": [{"q": "Demo", "unit": "kg", "target": 400}],
    },
}
HEADERS = {"X-PriceScout-Token": DEVICE}


@pytest.fixture
def alerts(tmp_path, monkeypatch):
    monkeypatch.setattr(sync_store, "DATABASE", tmp_path / "private" / "db.sqlite")
    monkeypatch.setenv("PRICESCOUT_PUSH_ORIGIN", "https://example.test")
    monkeypatch.setattr(main, "current", lambda: Market(DATA))
    monkeypatch.setattr(
        notifications,
        "invoke",
        lambda action: {"publicKey": "public", "privateKey": "secret"},
    )
    return TestClient(main.app)


def test_opt_in_references_public_records_and_unsubscribe(alerts):
    url = "/api/v1/alerts"
    assert alerts.get(url).json() == {"available": True, "key": "public"}
    assert alerts.post(url, json=PAYLOAD).status_code == 403
    assert (
        alerts.post(
            url, json=PAYLOAD, headers={**HEADERS, "Origin": "https://elsewhere.test"}
        ).status_code
        == 403
    )
    invalid = alerts.post(
        url, headers=HEADERS, json={**PAYLOAD, "unexpected": "secret"}
    )
    assert (
        invalid.status_code == 422
        and "secret" not in invalid.text
        and "endpoint" not in invalid.text
    )
    result = alerts.post(url, headers=HEADERS, json=PAYLOAD)
    assert result.status_code == 200 and result.json()["enabled"]
    assert (
        result.headers["cache-control"] == "no-store"
        and "subscription" not in result.text
    )
    assert (
        alerts.post(
            url, headers={"X-PriceScout-Token": "3" * 64}, json=PAYLOAD
        ).status_code
        == 409
    )
    assert (
        alerts.post(
            url,
            headers=HEADERS,
            json={
                **PAYLOAD,
                "preferences": {**PAYLOAD["preferences"], "targets": {"other": 300}},
            },
        ).status_code
        == 422
    )
    with sync_store.session() as db:
        item = db.execute("SELECT * FROM alerts").fetchone()
        assert DEVICE not in str(dict(item))
        assert (
            json.loads(item["registration"])["references"]["netto-a"]["codes"]
            == ROW["codes"]
        )
    assert (os.stat(sync_store.DATABASE.parent).st_mode & 0o077) == 0
    assert (
        alerts.post(
            url, headers={"X-PriceScout-Token": "4" * 64}, json={"enabled": False}
        ).status_code
        == 200
    )
    with sync_store.session() as db:
        assert db.execute("SELECT count(*) FROM alerts").fetchone()[0] == 1
    assert not alerts.post(url, headers=HEADERS, json={"enabled": False}).json()[
        "enabled"
    ]
    with sync_store.session() as db:
        assert db.execute("SELECT count(*) FROM alerts").fetchone()[0] == 0


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://fcm.googleapis.com/fcm/send/aaaaaaaaaaaaaaaaaaaaaaa",
        "https://127.0.0.1/x",
        "https://other.invalid/",
        "https://web.push.apple.com.attacker.invalid/token",
        "https://fcm.googleapis.com@other.invalid/fcm/send/abc",
        "https://web.push.apple.com/abc?anything=abcd",
        "https://web.push.apple.com/../admin",
        "https://updates.push.services.mozilla.com/wpush/v2/x",
    ],
)
def test_rejects_non_vendor_targets(endpoint):
    with pytest.raises(ValidationError):
        notifications.Subscription.model_validate(
            {**PAYLOAD["subscription"], "endpoint": endpoint}
        )


def test_delivery_uses_public_file_and_expires_without_another_send(
    alerts, tmp_path, monkeypatch
):
    url = "/api/v1/alerts"
    assert alerts.post(url, headers=HEADERS, json=PAYLOAD).status_code == 200
    path = tmp_path / "dk.gz"
    snapshot.publish(path, DATA)

    def deliver(command, batch):
        assert command == "deliver"
        assert batch["file"] == str(tmp_path / "dk.mobile.gz") and batch["day"] == DAY
        assert list(batch["devices"][0]["references"]) == ["netto-a"]
        return [{"matches": {"id": 1000}, "sent": True}]

    monkeypatch.setattr(notifications, "invoke", deliver)
    assert notifications.deliver(path, DAY) == 1
    with sync_store.session() as db:
        assert json.loads(db.execute("SELECT matches FROM alerts").fetchone()[0]) == {
            "id": 1000
        }
        db.execute("UPDATE alerts SET expires=0")
    assert not notifications.deliver(path, DAY)


def test_subscription_retired_and_restricted_views_do_not_upload(
    alerts, tmp_path, monkeypatch
):
    url = "/api/v1/alerts"
    assert alerts.post(url, headers=HEADERS, json=PAYLOAD).status_code == 200
    monkeypatch.setattr(main.visibility, "allowed", lambda *a: (1, ("private",)))
    assert not alerts.get(url).json()["available"]
    assert alerts.post(url, headers=HEADERS, json=PAYLOAD).status_code == 403
    monkeypatch.setattr(notifications, "invoke", lambda *a: [{"expired": True}])
    notifications.deliver(tmp_path / "dk.gz", DAY)
    with sync_store.session() as db:
        assert not db.execute("SELECT * FROM alerts").fetchone()


def test_push_failure_is_redacted(monkeypatch, caplog):
    def fail(*args):
        raise sqlite3.Error("private data")

    monkeypatch.setattr(notifications, "deliver", fail)
    notifications.after_publish(None, DAY)
    assert "private data" not in caplog.text and "delivery failed" in caplog.text


@pytest.mark.skipif(
    not shutil.which("node")
    or not (notifications.PROGRAM.parent / "node_modules/web-push").exists(),
    reason="frontend dependencies required",
)
def test_worker_offline_uses_published_snapshot_without_a_matching_price(
    monkeypatch, tmp_path
):
    pair = notifications.invoke("keys")
    assert len(pair["publicKey"]) == 87 and len(pair["privateKey"]) == 43
    path = tmp_path / "sample.gz"
    snapshot.publish(path, DATA)
    # No subscription endpoint is present, even if an engine regression matched.
    results = notifications.invoke(
        "deliver",
        {
            "file": str(snapshot.lite(path)),
            "day": DAY,
            "devices": [
                {
                    "preferences": PAYLOAD["preferences"],
                    "references": {"netto-a": notifications.reference(ROW)},
                    "previous": {},
                }
            ],
        },
    )
    assert results == [{"matches": {}}]
