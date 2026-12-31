"""Token-protected shopping lists. Store only public item IDs, counts and check marks."""

import secrets
import time
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import Field, StrictBool, TypeAdapter

import planner
import sync_store

LIFETIME = 30 * 86400
MAX_LISTS = 5000
ItemID = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$")]


class Line(planner.Request):
    count: int = Field(strict=True, ge=1, le=999)
    done: StrictBool = False


Lines = Annotated[dict[ItemID, Line], Field(max_length=100)]
codec = TypeAdapter(Lines)


class Create(planner.Request):
    action: Literal["create"]
    items: Lines


class Change(planner.Request):
    action: Literal["change"]
    revision: int = Field(ge=1, strict=True)
    items: Lines


class Read(planner.Request):
    action: Literal["read"]


class Delete(planner.Request):
    action: Literal["delete"]
    owner: str = Field(pattern=r"^[a-f0-9]{64}$")


Operation = Annotated[Create | Change | Read | Delete, Field(discriminator="action")]


def prepare(db, now):
    db.execute("""CREATE TABLE IF NOT EXISTS shopping_lists(
        identity TEXT PRIMARY KEY, owner TEXT NOT NULL, revision INTEGER NOT NULL,
        items TEXT NOT NULL, expires INTEGER NOT NULL)""")
    db.execute("DELETE FROM shopping_lists WHERE expires<=?", (now,))


def validate(items, index, before):
    # A missing product can remain on a list after a refresh, or be removed.
    # Only the public index can authorise adding new listings and amounts.
    for key, line in items.items():
        if key in before and before[key].count >= line.count:
            continue
        row = index.rows.get(key)
        if not row or row.get("upcoming"):
            raise HTTPException(422, "Only public catalogue items can be shared")
        if row.get("limit") and not row.get("over") and line.count > row["limit"]:
            raise HTTPException(422, "Check the purchase limit")


def operate(identity, payload, index=None):
    now = int(time.time())
    expires = now + LIFETIME
    with sync_store.session() as db:
        prepare(db, now)
        row = db.execute(
            "SELECT * FROM shopping_lists WHERE identity=?", (identity,)
        ).fetchone()
        if isinstance(payload, Create):
            if row:
                raise HTTPException(409, "Choose a new share link")
            if (
                db.execute("SELECT COUNT(*) FROM shopping_lists").fetchone()[0]
                >= MAX_LISTS
            ):
                raise HTTPException(503, "Too many active shared lists")
            validate(payload.items, index, {})
            owner = secrets.token_hex(32)
            db.execute(
                "INSERT INTO shopping_lists VALUES(?,?,1,?,?)",
                (
                    identity,
                    sync_store.digest(owner),
                    codec.dump_json(payload.items).decode(),
                    expires,
                ),
            )
            return {
                "revision": 1,
                "items": payload.items,
                "owner": owner,
                "expires": expires,
            }
        if not row:
            raise HTTPException(404, "List expired or sharing stopped")
        if isinstance(payload, Delete):
            if not secrets.compare_digest(
                row["owner"], sync_store.digest(payload.owner)
            ):
                raise HTTPException(403, "Only the creator can stop sharing")
            db.execute("DELETE FROM shopping_lists WHERE identity=?", (identity,))
            return {"deleted": True}
        revision = row["revision"]
        before = codec.validate_json(row["items"])
        if isinstance(payload, Read):
            return {"revision": revision, "items": before, "expires": row["expires"]}
        if payload.revision != revision:
            raise HTTPException(409, "Shared list changed")
        validate(payload.items, index, before)
        db.execute(
            """UPDATE shopping_lists SET items=?,revision=revision+1,expires=?
            WHERE identity=?""",
            (codec.dump_json(payload.items).decode(), expires, identity),
        )
        return {"revision": revision + 1, "items": payload.items, "expires": expires}
