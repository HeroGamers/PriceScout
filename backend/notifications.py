"""Opt-in Web Push for public prices. No customer accounts or device tracking."""

import base64
import json
import logging
import os
import re
import secrets
import sqlite3
import subprocess
import time
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import Field, field_validator

import edge
import planner
import sync_store
from paths import ROOT
from snapshot import lite

log = logging.getLogger(__name__)
LIFETIME = 90 * 86400
MAX_DEVICES = 1000
PROGRAM = ROOT / "frontend" / "push.cjs"
if not PROGRAM.exists():
    PROGRAM = PROGRAM.with_suffix(".mjs")
# The HTTP client must never receive a shop- or user-specified host. Accept
# standard vendor subscription paths only. Web Push does not follow redirects.
ENDPOINT = re.compile(
    r"https://(?:fcm\.googleapis\.com/(?:fcm/send|wp)/"
    r"|updates\.push\.services\.mozilla\.com/wpush/v[12]/"
    r"|web\.push\.apple\.com/)[a-zA-Z0-9_:=-]{16,2048}"
)
Target = Annotated[int, Field(gt=0, le=9999999, strict=True)]
Listing = Annotated[str, Field(min_length=1, max_length=256)]


class Keys(planner.Request):
    auth: str = Field(pattern=r"^[a-zA-Z0-9_-]{22}$")
    p256dh: str = Field(pattern=r"^[a-zA-Z0-9_-]{87}$")

    @field_validator("p256dh")
    @classmethod
    def validate_key(cls, value):
        if not base64.urlsafe_b64decode(value + "=").startswith(b"\x04"):
            raise ValueError("Invalid public key")
        return value


class Subscription(planner.Request):
    endpoint: str = Field(max_length=2200)
    keys: Keys

    @field_validator("endpoint")
    @classmethod
    def vendor(cls, value):
        if not ENDPOINT.fullmatch(value):
            raise ValueError("Unsupported push service")
        return value


class Rule(planner.Request):
    q: str = Field(min_length=2, max_length=120, pattern=r"^[^\x00-\x1f]+$")
    fat: float = Field(default=0, ge=0, le=100)
    size: str = Field(default="", max_length=100)
    flavour: str = Field(default="", max_length=100)
    unit: Literal["pack", "kg", "l", "piece"]
    offers: bool = False
    member: bool = False
    target: Target | None = None


class Preferences(planner.Request):
    language: Literal["da", "en"]
    stores: list[planner.StoreID] = Field(min_length=1, max_length=128)
    channel: Literal["store", "online", "all"] = "all"
    member: bool = False
    area: str = Field(default="", max_length=80)
    targets: dict[Listing, Target] = Field(default_factory=dict, max_length=100)
    rules: list[Rule] = Field(default_factory=list, max_length=20)


class Revoke(planner.Request):
    enabled: Literal[False]


class Registration(planner.Request):
    subscription: Subscription
    preferences: Preferences


def origin():
    configured = os.environ.get("PRICESCOUT_PUSH_ORIGIN")
    return edge.public_origin(configured) if configured else None


def invoke(operation, payload=None):
    """Use stdin for all private fields. Don't inherit collector credentials."""
    result = subprocess.run(
        ["node", str(PROGRAM), operation],
        env={"PATH": os.environ.get("PATH", os.defpath)},
        input=json.dumps(payload).encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=120 if operation == "deliver" else 10,
    )
    return json.loads(result.stdout)


def prepare(db, now):
    db.execute(
        "CREATE TABLE IF NOT EXISTS notification_key(id INTEGER PRIMARY KEY,keys TEXT NOT NULL)"
    )
    db.execute("""CREATE TABLE IF NOT EXISTS alerts(
        device TEXT PRIMARY KEY, endpoint TEXT UNIQUE NOT NULL, registration TEXT NOT NULL,
        matches TEXT NOT NULL, expires INTEGER NOT NULL, revision TEXT NOT NULL
    )""")
    db.execute("DELETE FROM alerts WHERE expires<=?", (now,))


def keys(db):
    value = db.execute("SELECT keys FROM notification_key WHERE id=1").fetchone()
    if value:
        return json.loads(value[0])
    pair = invoke("keys")
    db.execute("INSERT INTO notification_key VALUES(1,?)", (json.dumps(pair),))
    return pair


def public_key():
    with sync_store.session() as db:
        prepare(db, int(time.time()))
        return keys(db)["publicKey"]


def reference(row):
    # Derive the identity entirely from public rows. Preserve it across SKU
    # changes so savedPrices can reject a replacement or follow the same GTIN.
    ref = {
        k: row[k]
        for k in (
            "name",
            "kind",
            "unit",
            "qty",
            "pieces",
            "packCount",
            "sizeConflict",
            "variantConflict",
            "strengthConflict",
        )
        if k in row
    }
    ref["codes"] = [
        c for c in row.get("codes", []) if c not in row.get("localCodes", [])
    ]
    return ref


def register(device, registration, index):
    prefs = registration.preferences
    if (
        not set(prefs.stores) <= index.stores.keys()
        or prefs.area not in planner.AREA_IDS
    ):
        raise HTTPException(422, "Unknown store or area")
    now = int(time.time())
    with sync_store.session() as db:
        prepare(db, now)
        record = db.execute(
            "SELECT registration FROM alerts WHERE device=?", (device,)
        ).fetchone()
        if (
            not record
            and db.execute("SELECT count(*) FROM alerts").fetchone()[0] >= MAX_DEVICES
        ):
            raise HTTPException(503, "Too many active subscriptions")
        previous = json.loads(record[0])["references"] if record else {}
        refs = {}
        for item in prefs.targets:
            if item in previous:
                refs[item] = previous[item]
            elif row := index.rows.get(item):
                refs[item] = reference(row)
            else:
                raise HTTPException(422, "Only public listings can be watched")
        keys(db)
        data = {**registration.model_dump(), "references": refs}
        expires = now + LIFETIME
        try:
            db.execute(
                """INSERT INTO alerts VALUES(?,?,?,'{}',?,?)
                ON CONFLICT(device) DO UPDATE SET endpoint=excluded.endpoint,
                registration=excluded.registration,expires=excluded.expires,
                revision=excluded.revision""",
                (
                    device,
                    sync_store.digest(registration.subscription.endpoint),
                    json.dumps(data),
                    expires,
                    secrets.token_hex(16),
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "This subscription is already in use") from None
    return {"enabled": True, "expires": expires}


def revoke(device):
    with sync_store.session() as db:
        prepare(db, int(time.time()))
        db.execute("DELETE FROM alerts WHERE device=?", (device,))
    return {"enabled": False}


def deliver(path, day):
    if not (subject := origin()) or not sync_store.DATABASE.exists():
        return 0
    with sync_store.session() as db:
        prepare(db, int(time.time()))
        active = db.execute("SELECT * FROM alerts").fetchall()
        if not active:
            return 0
        pair = keys(db)
    # The job deliberately loads only the completed public file. A request's
    # group grants, local price notes and private snapshots are never inputs.
    statuses = invoke(
        "deliver",
        {
            "file": str(lite(path)),
            "day": day,
            "vapid": {"subject": subject, **pair},
            "devices": [
                {**json.loads(r["registration"]), "previous": json.loads(r["matches"])}
                for r in active
            ],
        },
    )
    sent = 0
    with sync_store.session() as db:
        for record, result in zip(active, statuses, strict=True):
            where = (record["device"], record["revision"])
            if result.get("expired"):
                db.execute("DELETE FROM alerts WHERE device=? AND revision=?", where)
            elif "matches" in result:
                db.execute(
                    "UPDATE alerts SET matches=? WHERE device=? AND revision=?",
                    (json.dumps(result["matches"]), *where),
                )
                sent += int(result.get("sent", False))
    return sent


def after_publish(path, day):
    try:
        count = deliver(path, day)
        if count:
            log.info("Delivered %d PriceScout alerts", count)
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        sqlite3.Error,
        subprocess.SubprocessError,
    ):
        log.warning(
            "Notification delivery failed. The published prices remain available."
        )
