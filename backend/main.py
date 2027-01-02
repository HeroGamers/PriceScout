"""Local catalogue reads plus an explicit, bounded barcode discovery endpoint."""

import asyncio
import base64
import gzip
import json
import logging
import os
import re
import sys
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import Field

import access
import checks
import edge
import flyer_history
import insights
import labels
import live_basket
import notifications
import packs
import photos
import planner
import previous
import product_groups
import references
import shelves
import shopping
import social
import source_health
import sync_store
import timing
import visibility
from catalog import DATA, today
from market import Market, distinct
from paths import ROOT
from planner import Basket, Batch, Filters
from products import global_code, valid_gtin
from snapshot import lite, stock_exclusions
from sources import branches, open_prices


def refresh_due(now, progress):
    """Keep one after-10am attempt per local day across API restarts."""
    if now.hour < 10:
        return False
    try:
        stamp = datetime.fromtimestamp(progress.stat().st_mtime, now.tzinfo)
    except FileNotFoundError:
        return True
    return stamp < now.replace(hour=10, minute=0, second=0, microsecond=0)


async def refresh():
    # Keep one local worker. Only publish a complete snapshot.
    zone = ZoneInfo("Europe/Copenhagen")
    attempted = None
    while True:
        now = datetime.now(zone)
        if attempted != now.date() and refresh_due(now, DATA / "collection.json"):
            attempted = now.date()
            task = await asyncio.create_subprocess_exec(
                sys.executable, str(ROOT / "backend/catalog.py")
            )
            try:
                status = await task.wait()
            except asyncio.CancelledError:
                if task.returncode is None:
                    with suppress(ProcessLookupError):
                        task.terminate()
                    await task.wait()
                raise
            if status:
                logging.getLogger(__name__).warning(
                    "Daily import failed. Keeping previous snapshot."
                )
        await asyncio.sleep(900)


@asynccontextmanager
async def lifespan(app):
    if mcp_app is not None:
        async with mcp_app.router.lifespan_context(mcp_app):
            yield
        return
    if public or managed:
        yield
        return
    task = asyncio.create_task(refresh())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


managed = os.getenv("PRICESCOUT_MANAGED") == "1"
public = edge.public_origin(os.getenv("PRICESCOUT_PUBLIC_ORIGIN", ""))
app = FastAPI(
    redirect_slashes=not public,
    title="PriceScout DK",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
    version="1.0",
    description=(
        "Local Danish grocery data. Prices and deposits use øre (100 per DKK), quantities use g or ml. "
        "Legacy rate uses DKK per kg or litre. All day boundaries are Europe/Copenhagen. "
        "Search, product and shopping-plan endpoints read a single local snapshot. "
        "Dated online stock counts do not guarantee local availability or delivery."
    ),
)
file = DATA / "dk.gz"
users_file = Path(os.environ.get("PRICESCOUT_USERS_FILE", DATA / "users.toml"))
access.register(app, users_file, public)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Avoid reflecting a push endpoint, subscription key or device data.
    if request.url.path.rstrip("/") in {"/api/v1/alerts", "/api/v1/baskets/live"}:
        return JSONResponse(
            {"detail": "Invalid shopping request"},
            status_code=422,
            headers={"Cache-Control": "no-store"},
        )
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def delivery(request: Request, call_next):
    if public and (blocked := edge.guard(request, public)):
        return blocked
    if (public or managed) and not file.is_file():
        return Response(
            "PriceScout is preparing its first catalogue.",
            status_code=503,
            headers={"Cache-Control": "no-store", "Retry-After": "300"},
        )
    try:
        # MCP clients authenticate explicitly. Browser sessions stay on the website.
        groups = (
            set()
            if request.url.path == "/mcp" and "authorization" not in request.headers
            else access.groups(request, users_file, public)
        )
        visible = visibility.allowed(file, groups)
    except HTTPException as error:
        return Response(
            status_code=error.status_code,
            headers={"Cache-Control": "no-store", "WWW-Authenticate": "Bearer"},
        )
    except (ValueError, OSError, KeyError, TypeError):
        return Response(
            "Collector configuration requires attention",
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )
    token = visibility.scope.set(visible)
    try:
        response = await call_next(request)
    finally:
        visibility.scope.reset(token)
    if public:
        edge.cache(request, response, datetime.now(edge.ZONE))
    if (
        access.COOKIE in request.cookies
        or "authorization" in request.headers
        or request.url.path.rstrip("/") in {"/login", "/logout"}
        or "set-cookie" in response.headers
    ):
        if "Cloudflare-CDN-Cache-Control" in response.headers:
            del response.headers["Cloudflare-CDN-Cache-Control"]
        response.headers["Cache-Control"] = "private, no-store"
    if users_file.exists():
        response.headers.add_vary_header("Authorization, Cookie")
    # Browsers suppress the Origin of form posts with no-referrer.
    response.headers["Referrer-Policy"] = (
        "same-origin" if request.url.path in {"/login", "/logout"} else "no-referrer"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Permissions-Policy"] = (
        "camera=(self), geolocation=(), microphone=()"
    )
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'self'; "
        "frame-ancestors 'none'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; font-src 'self' data:; "
        "img-src 'self' data: blob:; media-src 'self' blob:; worker-src 'self' blob:"
    )
    if request.url.path == "/receipt-ocr/worker.min.js":
        # Only the on-demand, same-origin OCR worker compiles WebAssembly.
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; "
            "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
        )
    return response


@app.get("/docs", include_in_schema=False)
@app.get("/redoc", include_in_schema=False)
def interactive_docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="PriceScout DK · API",
        swagger_js_url="/swagger/swagger-ui-bundle.js",
        swagger_css_url="/swagger/swagger-ui.css",
        swagger_favicon_url="/icon.svg",
        swagger_ui_parameters={"validatorUrl": None, "persistAuthorization": False},
    )


class PublishedCatalogue:
    """Keep the original rows and one read-only search index per publication and scope."""

    def __init__(self, data, day):
        self.data = data
        self.day = day
        self.generation = None
        self.index = None
        self.items = None
        self.slots = None

    def market(self, generation):
        if self.index is not None and self.generation == generation:
            return self.index
        # Always start with the published rows. An expired check can disappear,
        # and a price correction must not append the same history twice.
        data = self.data
        if generation:
            if self.slots is None:
                self.slots = checks.listing_slots(data["items"])
            data = {
                **data,
                "items": data["items"].copy(),
                "stores": data["stores"].copy(),
                "dates": data["dates"].copy(),
            }
            checks.extend(
                data["items"],
                data["stores"],
                data["dates"],
                self.day,
                slots=self.slots,
                sold_out=data.get("soldOut"),
            )
        # A multi-store reply often contains only prices we already have.
        if (
            self.index is not None
            and self.items is not None
            and len(data["items"]) > len(self.items)
            and data["items"][: len(self.items)] == self.items
        ):
            self.index = self.index.with_discoveries(data, len(self.items))
        elif (
            self.index is None
            or self.items != data["items"]
            or self.index.stores != data["stores"]
            or self.index.dates != data["dates"]
        ):
            self.index = Market(data, self.day, previous=self.index)
        self.items = data["items"]
        self.generation = generation
        return self.index


@lru_cache(maxsize=3)
def published(path, version: int, day: str, visible):
    with gzip.open(lite(path), "rb") as stream:
        data = json.load(stream)
    if visible:
        visibility.extend(data, path, *visible)
    return PublishedCatalogue(data, day)


def snapshot(version: int, day: str, checks_version: int, visible=None):
    # A lookup can finish while the importer is compressing its snapshot.
    # The export's modification time does not establish which codes it read.
    return published(file, version, day, visible).market(checks_version)


read_lock = Lock()


def current():
    with read_lock:
        return snapshot(
            visibility.version(file),
            today().isoformat(),
            checks.generation(),
            visibility.scope.get(),
        )


def catalog_tag(path):
    stat = path.stat()
    return f'"{stat.st_mtime_ns}-{stat.st_size}"'


@app.get("/api/v1/photos/{item_id}", include_in_schema=False)
def product_photo(item_id: str, request: Request):
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
        raise HTTPException(403)
    row = current().rows.get(item_id)
    image = photos.thumbnail(row.get("image")) if row else None
    if not image:
        return Response(status_code=204, headers={"Cache-Control": "no-store"})
    raw, mime = image
    return Response(
        content=raw,
        media_type=mime,
        headers={
            "Cache-Control": "private, max-age=3600",
            "Cross-Origin-Resource-Policy": "same-origin",
        },
    )


if public:

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    def public_index(request: Request):
        def public_market():
            with read_lock:
                return snapshot(
                    file.stat().st_mtime_ns,
                    today().isoformat(),
                    checks.generation(),
                    None,
                )

        tags = social.metadata(public, request.query_params, public_market)
        html = (ROOT / "frontend/build/index.html").read_text()
        return HTMLResponse(
            html.replace("</head>", tags + "</head>", 1).replace(
                'href="/api/v1/catalog?compact=true"',
                'data-manifest href="/api/v1/info"',
            )
        )

    @app.get("/catalog/dk/{version}.json", include_in_schema=False)
    def published_catalog(version: str):
        path = file.parent / "published" / f"{version}.gz"
        if (DATA / "restricted.json").exists() and edge.manifest(file, public)[
            "catalogueETag"
        ] != f'"{version}"':
            raise HTTPException(404)
        if not re.fullmatch("[a-f0-9]{64}", version) or not path.is_file():
            raise HTTPException(404)
        return FileResponse(
            path,
            media_type="application/json",
            headers={
                "Content-Encoding": "gzip",
                "ETag": f'"{version}"',
                "X-PriceScout-Catalogue": "public",
            },
        )


@app.get("/api/v1/catalog/manifest", include_in_schema=False)
@app.get("/api/v1/info")
def info():
    """Share address and mobile catalogue validator. Public mode adds a versioned URL."""
    if visible := visibility.scope.get():
        return {
            "market": "dk",
            "shareOrigin": public or references.share_origin(),
            "catalogueETag": visibility.tag(visible, True),
            "catalog": "/api/v1/catalog?compact=true",
        }
    if public:
        return edge.manifest(file, public)
    return {
        "shareOrigin": references.share_origin(),
        "catalogueETag": catalog_tag(lite(file)) if file.exists() else None,
    }


@app.get("/api/v1/catalog")
def catalog(request: Request, compact: bool = False):
    """Entire gzip JSON export. compact=true packs change points for the mobile client."""
    if visible := visibility.scope.get():
        etag = visibility.tag(visible, compact)
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers={"ETag": etag})
        return Response(
            visibility.export(file, visible, compact),
            media_type="application/json",
            headers={"Content-Encoding": "gzip", "ETag": etag},
        )
    path = lite(file) if compact else file
    if public and compact:
        etag = edge.manifest(file, public)["catalogueETag"]
        path = file.parent / "published" / f"{etag[1:-1]}.gz"
    else:
        etag = catalog_tag(path)
    if request.headers.get("if-none-match") == etag:
        return Response(
            status_code=304, headers={"ETag": etag, "Cache-Control": "no-cache"}
        )
    return FileResponse(
        path,
        media_type="application/json",
        headers={
            "Content-Encoding": "gzip",
            "ETag": etag,
            "Cache-Control": "no-cache",
            "X-PriceScout-Catalogue": "public",
        },
    )


@app.get("/api/v1/community/prices", operation_id="community_price_observations")
def community_prices(request: Request, code: str | None = None):
    """Separate Danish Open Prices observations. No stock or current price guarantee."""
    key = "all" if code is None else global_code(code)
    if not key:
        raise HTTPException(422, "An unrestricted GTIN is required")
    path = open_prices.CACHE / open_prices.FILE
    if not path.exists():
        return JSONResponse(
            open_prices.read(open_prices.CACHE), headers={"Cache-Control": "no-store"}
        )
    etag = f'"community-{path.stat().st_mtime_ns}-{key}"'
    headers = {"ETag": etag, "Cache-Control": "no-cache"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    if code is not None:
        return JSONResponse(
            open_prices.for_code(code, open_prices.CACHE), headers=headers
        )
    return FileResponse(path, media_type="application/json", headers=headers)


@app.get("/offline.html", response_class=HTMLResponse)
def offline():
    template = (ROOT / "frontend/build/portable.template").read_bytes()
    sightings = open_prices.CACHE / open_prices.FILE
    if sightings.exists():
        template = template.replace(
            b"__COMMUNITY__", base64.b64encode(sightings.read_bytes())
        )
    else:
        template = template.replace(b"__COMMUNITY__", b"")
    return HTMLResponse(
        template.replace(b"__SNAPSHOT__", base64.b64encode(lite(file).read_bytes())),
        headers={"Content-Disposition": "attachment; filename=PriceScout.html"},
    )


class Page(Filters):
    limit: int = Field(default=30, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=1_000_000)
    include_history: bool = False


class SearchOptions(Page):
    q: str = Field(min_length=2, max_length=100)
    department: shelves.Department = ""
    label: shelves.Label = ""
    sort: Literal["best", "unit", "price"] = Field(
        default="best",
        description="Best prioritizes relevance, then price per kg, litre or egg, then pack price. Unknown unit prices follow known ones within each match tier.",
    )
    qty: float = Field(default=0, ge=0, le=25000)
    unit: Literal["", "ml", "g"] = ""
    flavour: str = Field(default="", max_length=80)
    max_fat_percent: int = Field(default=0, ge=0, le=100)
    upcoming: bool = False
    group_by_product: bool = Field(
        default=False,
        description="Combine known packs and reviewed flyer options. Current text search only. Returns product_group with a shareable path and announced savings.",
    )
    group_by_pack: bool = Field(
        default=False,
        description="Show the lowest price for one pack with verified matching stores in pack_group. Grouping precedes pagination.",
    )


class Coming(Page):
    q: str = Field(default="", max_length=100)


class HistoryOptions(Filters):
    days: int = Field(
        default=365,
        ge=0,
        le=3650,
        description="Calendar days including today. Zero requests all observations.",
    )
    same_code: bool = False


def paged(index: Market, rows, opts: Page):
    selected = rows[opts.offset : opts.offset + opts.limit]
    end = opts.offset + len(selected)
    return {
        **index.metadata(),
        "total": len(rows),
        "offset": opts.offset,
        "next_offset": end if end < len(rows) else None,
        "items": [index.render(row, history=opts.include_history) for row in selected],
    }


def require_item(index, item_id):
    row = index.rows.get(item_id)
    if row is None:
        raise HTTPException(404, "Unknown or expired listing")
    return row


@app.get("/api/v1/sources", operation_id="source_coverage")
def sources():
    """Primary price sources, including overlaps before search grouping."""
    index = current()
    manifest = DATA / "catalogue.json"
    metadata = json.loads(manifest.read_bytes()) if manifest.exists() else {}
    if not hasattr(index, "source_counts"):
        index.source_counts = source_health.coverage(index)
    return {
        **index.source_counts,
        "review": metadata.get("review")
        if metadata.get("day") == index.snapshot_day
        and not (DATA / "restricted.json").exists()
        else None,
        "collection": None
        if (DATA / "restricted.json").exists()
        else source_health.collection(DATA / "collection.json"),
        "expired_ads": flyer_history.read(DATA, index.day),
    }


@app.get("/api/v1/flyers/history", operation_id="expired_flyers")
def expired_flyers(
    q: Annotated[str, Query(min_length=2, max_length=100)],
    store: Annotated[str, Query(max_length=80)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    """Expired ad evidence in øre. A campaign may have several sources or revisions."""
    day = today().isoformat()
    return {
        "day": day,
        "currency": "DKK",
        "minor_unit": "øre",
        "ads": flyer_history.read(DATA, day, q, store, limit),
    }


@app.get("/api/v1/stores", operation_id="list_stores")
def stores():
    """Available sellers and the number of listings in each part of the index."""
    index = current()
    return {
        **index.metadata(),
        "areas": index.areas,
        "stores": [
            {
                "id": code,
                "name": label,
                "current": index.counts[code],
                "upcoming": index.future_counts[code],
                "with_price_changes": index.history_counts[code],
                "with_codes": index.code_counts[code],
                "as_of": index.dates[code],
                "channels": sorted(index.channels[code]),
            }
            for code, label in index.stores.items()
        ],
    }


@app.get("/api/v1/branches", operation_id="find_branches")
def find_branches(
    place: str = Query(
        min_length=2,
        max_length=64,
        description="Danish postcode or town prefix, e.g. 8000, Aarhus, or Århus.",
    ),
    store: str = Query(default="", max_length=64),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1000000),
):
    """Public grocery addresses from Fødevarestyrelsen. Does not verify local prices, opening hours or stock. Stores covers all matching pages."""
    index = current()
    return branches.lookup(index.directory, index.day, place, store, limit, offset)


@app.get("/api/v1/search", operation_id="search_prices")
def search(params: Annotated[SearchOptions, Query()]):
    """Search common English grocery terms, Danish product names and barcodes. Repeat stores for a subset of sellers."""
    index = current()
    rows = index.search(
        params.q,
        replace(params.scope(), member=True),
        sort=params.sort,
        max_fat=params.max_fat_percent,
        upcoming=params.upcoming,
        flavour=params.flavour,
        qty=params.qty,
        unit=params.unit,
        collapse=False,
    )
    rows = distinct(
        shelves.select(rows, params.department, params.label), stale=index.stale
    )
    # Report individual conditional listings before grouping and pagination.
    # The public result set and its order stay independent of opt-in prices.
    member_count = sum(bool(r.get("member")) for r in rows)
    if not params.member:
        rows = [r for r in rows if not r.get("member")]
    if params.group_by_product:
        if params.group_by_pack or params.upcoming or valid_gtin(params.q.strip()):
            raise HTTPException(
                422,
                "Product grouping requires current text results without pack grouping",
            )
        visible = product_groups.group_rows(index, rows, params.q, params.scope())
    else:
        visible = index.grouped(rows) if params.group_by_pack else rows
    result = paged(index, visible, params)
    result["hidden_member_count"] = 0 if params.member else member_count
    if params.group_by_pack or params.group_by_product:
        result["listing_total"] = len(rows)
    return result


@app.get("/api/v1/upcoming", operation_id="list_upcoming_offers")
def upcoming(params: Annotated[Coming, Query()]):
    """Dated future promotions in start-date order."""
    index = current()
    rows = (
        index.search(params.q, params.scope(), upcoming=True)
        if params.q
        else index.listings(params.scope(), upcoming=True)
    )
    return paged(index, sorted(rows, key=lambda i: (i["starts"], i["price"])), params)


@app.get("/api/v1/barcodes/{code}", operation_id="find_barcode")
def barcode(code: str, params: Annotated[Filters, Query()]):
    """Cached GTIN hits. Name-based guesses are separated from observed codes."""
    if not valid_gtin(code):
        raise HTTPException(422, "Expected a valid GTIN-8, UPC-A, EAN-13 or GTIN-14")
    index = current()
    scope = params.scope()
    return {
        **index.metadata(),
        "code": code,
        "items": [index.render(r) for r in index.barcode(code, scope)],
        "possible": [
            index.render(r) for r in index.barcode(code, scope, possible=True)
        ],
        "flyer_matches": [index.render(r) for r in index.barcode_flyers(code, scope)],
    }


@app.get("/api/v1/products/{key}", operation_id="compare_product")
def product(key: str, params: Annotated[HistoryOptions, Query()]):
    """Compare a product within the selected stores. Named flyer options carry no inferred GTIN."""
    index = current()
    scope = params.scope()
    if key not in index.products:
        raise HTTPException(404, "Unknown product")
    rows = [r for r in index.products[key] if scope.includes(r) and not index.stale(r)]
    now = sorted((r for r in rows if not r.get("upcoming")), key=product_groups.order)
    upcoming = [r for r in rows if r.get("upcoming")]
    return {
        **index.metadata(),
        "product_key": key,
        "path": "/?product=" + key,
        "items": [index.render(r) for r in now],
        "upcoming": [index.render(r) for r in upcoming],
        "upcoming_saving": product_groups.saving(now, upcoming, scope, index.day),
        "prior_lows": product_groups.prior_lows(now, index.day),
        "series": [index.history(r, params.days) for r in now if not r.get("flyer")],
    }


@app.get("/api/v1/items/{item_id}", operation_id="get_listing")
def item(item_id: str):
    """One current or scheduled listing, including its sparse price history."""
    index = current()
    return {
        **index.metadata(),
        "item": index.render(require_item(index, item_id), history=True),
    }


@app.get("/api/v1/items/{item_id}/last-seen", operation_id="resolve_shared_listing")
def last_seen(item_id: str):
    """Resolve a saved or shared link, including recently retired listings.

    Retired IDs include current barcode candidates where available. No expired price is quoted.
    """
    index = current()
    if row := index.rows.get(item_id):
        return {
            "status": "upcoming" if row.get("upcoming") else "current",
            "listing": references.reference(row, index.stores, index.dates),
        }
    old = index.expired.get(item_id) or references.retired(
        DATA / "references.sqlite", item_id, index.day
    )
    if not old or (
        (DATA / "restricted.json").exists() and old["store"] not in index.stores
    ):
        raise HTTPException(404, "Unknown product link")
    candidates = {
        r["id"]: r
        for code in old["codes"]
        for r in index.barcode(code)
        if not index.stale(r)
        and timing.specific(r)
        and (not old["qty"] or (r["qty"], r["unit"]) == (old["qty"], old["unit"]))
    }
    return {
        "status": "retired",
        "listing": old,
        **({"sold_out_on": stamp} if (stamp := index.sold_out.get(item_id)) else {}),
        "barcode_candidates": [
            insights.summary(index, r) for r in list(candidates.values())[:10]
        ],
    }


class OfferOptions(Filters):
    packs: int = Field(
        default=1,
        ge=1,
        le=999,
        description="Whole packs of the selected size. Does not mix pack sizes.",
    )
    fee: list[
        Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}:[0-9]{1,7}$")]
    ] = Field(
        default_factory=list,
        max_length=128,
        description="Estimated extra cost in øre per seller. Repeat for more shops, e.g. fee=nemlig:2995.",
    )


@app.get("/api/v1/items/{item_id}/offers", operation_id="compare_listing")
def compare(item_id: str, params: Annotated[OfferOptions, Query()]):
    """Separate barcode evidence, name and size suggestions, alternate sizes and upcoming promotions."""
    index = current()
    row = require_item(index, item_id)
    scope = params.scope()
    fees = {}
    for pair in params.fee:
        seller, amount = pair.split(":")
        if seller not in index.stores or seller in fees:
            raise HTTPException(
                422, "Each fee must name a different seller in /api/v1/stores."
            )
        fees[seller] = int(amount)

    def render(groups):
        return {key: [index.render(i) for i in group] for key, group in groups.items()}

    alternatives = index.alternatives(row, scope)
    future = index.alternatives(row, scope, upcoming=True)
    item = index.render(row)
    quantity = timing.compare(
        index, row, scope, params.packs, future["same_code"], fees
    )
    if timing.specific(row):
        quantity["product_path"] = item["product_path"] + "&packs=" + str(params.packs)
    return {
        **index.metadata(),
        "item": item,
        **render(alternatives),
        "lower_price_leads": index.price_leads(row, alternatives, scope),
        "upcoming": render(future),
        "quantity": quantity,
    }


class PackOptions(Filters):
    container: Literal["any", "can", "bottle"] = "any"
    pieces: int = Field(
        ge=1, le=48, description="Desired exact number of individual units"
    )


@app.get("/api/v1/items/{item_id}/packs", operation_id="compare_pack_choices")
def pack_choices(item_id: str, params: Annotated[PackOptions, Query()]):
    """Cheapest mix per store plus standalone pack sizes for a labelled drink.

    Requires a known flavour and per-piece volume. Plans exclude stale prices and variant groups.
    flyers_check_variant lists separate ads for one matching pack, subject to in-store verification.
    Deposit is null unless all item deposits are known. Marketing families need not share a barcode.
    """
    index = current()
    result = packs.comparison(
        index,
        require_item(index, item_id),
        params.pieces,
        params.scope(),
        container=params.container,
    )
    if result is None:
        raise HTTPException(
            422, "Expected a known product variant and individual drink volume"
        )
    return result


@app.get("/api/v1/items/{item_id}/history", operation_id="price_history")
def history(item_id: str, params: Annotated[HistoryOptions, Query()]):
    """Latest-first observed changes. Median and quartiles weight each observation once.

    Entries in older_assumed_size have an unverified historical pack size.
    They are never used in changes, summaries or basket plans. monthly_price_drops
    describes 24 complete months with time for recovery. Null means too little
    evidence. A month without records is unknown. Repetition is descriptive.
    """
    index = current()
    row = require_item(index, item_id)
    rows = [row]
    if params.same_code:
        rows.extend(i for i in index.exact(row, params.scope()) if i["id"] != row["id"])
    return {
        **index.metadata(),
        "days": params.days,
        "series": [index.history(i, params.days) for i in rows],
    }


@app.post("/api/v1/offers/batch", operation_id="price_ingredients")
def batch(request: Batch, response: Response):
    """Independently price up to 50 ingredients. An unknown container or ambiguous variant has no total."""
    response.headers["Cache-Control"] = "no-store"
    return planner.batch(current(), request)


@app.post("/api/v1/baskets/quote", operation_id="quote_basket")
def quote(request: Basket, response: Response):
    """Compare whole-pack quotes including supplied store_fees once per shop.

    Omit max_stores to compare single_store, two_stores and best. Tied
    totals favour fewer shops. Use a complete single-store total as the
    savings baseline. Check split_limited before claiming an optimum.

    Amounts are integer øre. Total excludes pant. The estimated payment
    with known pant is with_known_deposit. Stock, minimums and any extra
    costs that the caller did not specify are not checked.

    With history_days and a complete result, history describes the packs
    in best. Independent minima may be from different dates. A same-day
    sum requires a price observation for every line on that date. These
    historical comparisons omit fees, pant, purchase limits and bundles.
    """
    response.headers["Cache-Control"] = "no-store"
    market = current()
    if set(request.store_fees).difference(market.stores):
        raise HTTPException(422, "Unknown seller in store_fees. See /api/v1/stores.")
    return planner.quote_basket(market, request)


@app.post("/api/v1/baskets/plan", operation_id="plan_shopping")
def plan_shopping(request: shopping.Shopping, response: Response):
    """Plan confirmed purchases over 1–14 days. Totals and budgets are øre before refundable pant. Alternatives are indices into plans."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return shopping.plan_shopping(current(), request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/v1/comparisons", operation_id="compare_batch")
def compare_batch(request: insights.CompareBatch, response: Response):
    """Up to five current same-code offers and historical summaries per listing."""
    response.headers["Cache-Control"] = "no-store"
    return insights.comparisons(current(), request)


@app.get("/api/v1/items/{item_id}/evaluate", operation_id="evaluate_price")
def evaluate_price(
    item_id: str,
    days: Annotated[int, Query(ge=1, le=365)] = 90,
    price: Annotated[int | None, Query(gt=0)] = None,
):
    """Compare a pack price in øre to earlier change records and separate daily evidence."""
    index = current()
    return insights.evaluate(index, require_item(index, item_id), days, price)


@app.get("/api/v1/items/{item_id}/label", operation_id="food_label")
def food_label(item_id: str):
    """Cached declaration and optional Open Food Facts evidence. Absence is unknown."""
    index = current()
    return labels.label(DATA, index, require_item(index, item_id))


class Browse(Filters):
    category: str = Field(default="", max_length=150)
    limit: int = Field(default=15, ge=1, le=50)
    offset: int = Field(default=0, ge=0, le=1000000)


class ShelfBrowse(Browse):
    department: shelves.Department = ""
    label: shelves.Label = ""


class Deals(Browse):
    q: str = Field(default="", max_length=100)
    days: int = Field(default=90, ge=1, le=365)
    min_percent: int = Field(default=15, ge=0, le=100)


@app.get("/api/v1/categories", operation_id="browse_categories")
def browse_categories(params: Annotated[ShelfBrowse, Query()]):
    """List available category, department and label keys or browse matching current products by pack price."""
    return insights.browse(
        current(),
        params.scope(),
        params.category,
        params.limit,
        params.offset,
        department=params.department,
        label=params.label,
    )


@app.get("/api/v1/deals", operation_id="find_deals")
def find_deals(params: Annotated[Deals, Query()]):
    """Rank current packs below the median of at least five prior price records."""
    return insights.deals(
        current(),
        params.scope(),
        params.q,
        params.category,
        params.days,
        params.min_percent,
        params.limit,
        params.offset,
    )


@app.get("/api/v1/previous", operation_id="previous_prices")
def previous_prices(
    q: Annotated[str, Query(min_length=3, max_length=100)],
    response: Response,
    stores: Annotated[str, Query(max_length=1800)] = "",
):
    """Historical observations only. Availability and current prices are unknown."""
    response.headers["Cache-Control"] = "no-store"
    index = current()
    selected = set(index.stores)
    if stores:
        selected.intersection_update(stores.split(","))
    rows = previous.search(DATA, q, index.day, sorted(selected), limit=200)
    return {
        "items": [
            r
            for r in rows
            if not any(
                item["store"] == r["store"]
                and not item.get("upcoming")
                and not index.stale(item)
                for item in index.codes.get(r["code"].zfill(14), ())
            )
        ][:30]
    }


class BarcodeRequest(planner.Request):
    refresh: bool = False
    code: str = Field(min_length=8, max_length=14)
    stores: list[planner.StoreID] | None = Field(
        default=None, min_length=1, max_length=128
    )


@app.get("/api/v1/checks/sources", operation_id="barcode_sources")
def barcode_sources():
    """Public seller coverage for voluntary live lookups. Does not contact a retailer."""
    return {
        "stores": checks.stores(),
        "branches": checks.salling_scan.BRANCHES,
        "sources": {k: sorted(v) for k, v in checks.providers().items()},
    }


@app.get("/api/v1/discoveries", operation_id="recent_discoveries")
def discoveries():
    """Recent verified lookups. Merge on seller and code with the downloaded export."""
    rows = checks.additions(today().isoformat())
    if rows and file.exists():
        sold_out = stock_exclusions(file, catalog_tag(file))
        rows = [r for r in rows if not checks.sold_out_at_shop(r, sold_out)]
    labels = checks.stores()
    return {
        "items": rows,
        "stores": {row["store"]: labels[row["store"]] for row in rows},
    }


@app.post("/api/v1/checks", operation_id="check_missing_barcode")
def check_barcode(payload: BarcodeRequest, request: Request, response: Response):
    """Check uncovered sellers for an exact barcode. A store selection or refresh includes partial hits."""
    origin = request.headers.get("origin")
    if origin and origin != (public or f"{request.url.scheme}://{request.url.netloc}"):
        raise HTTPException(403, "Cross-origin checks disabled")
    response.headers["Cache-Control"] = "no-store"
    if not valid_gtin(payload.code):
        raise HTTPException(422, "Invalid barcode")
    index = current()
    known = [
        r
        for r in index.codes.get(payload.code.zfill(14), ())
        if not r.get("upcoming") and not index.stale(r)
    ]
    if known and not payload.refresh and payload.stores is None:
        return {
            "status": "indexed",
            "items": [index.render(row, history=True) for row in known],
            "stores": index.stores,
            "cached": True,
            "scheduled": any(row.get("codeSource") == "checked" for row in known),
        }
    if not global_code(payload.code):
        raise HTTPException(422, "Retailer-local code cannot be checked across sellers")
    if "application/x-ndjson" in request.headers.get("accept", "").lower():

        def updates():
            with httpx.Client(timeout=10) as client:
                for result in checks.missing_updates(
                    index, payload.code, payload.stores or checks.stores(), client
                ):
                    yield json.dumps({**result, "stores": checks.stores()}) + "\n"

        return StreamingResponse(
            updates(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )
    with httpx.Client(timeout=10) as client:
        result = checks.missing(
            index, payload.code, payload.stores or checks.stores(), client
        )
    if result["status"] == "pending":
        response.status_code = 202
        response.headers["Retry-After"] = "2"
    return {**result, "stores": checks.stores()}


@app.post("/api/v1/baskets/live", operation_id="live_basket")
def sync_basket(request: Request, response: Response, payload: live_basket.Operation):
    """Create, read, conditionally replace, or delete an expiring shared basket."""
    response.headers["Cache-Control"] = "private, no-store"
    identity = sync_store.identity(request, public)
    if isinstance(payload, (live_basket.Create, live_basket.Change)):
        if visibility.scope.get():
            raise HTTPException(403, "Sharing requires the public catalogue")
        return live_basket.operate(identity, payload, current())
    return live_basket.operate(identity, payload)


@app.get("/api/v1/alerts", operation_id="notification_settings")
def alerts(response: Response):
    """Report support and a public Web Push application key."""
    response.headers["Cache-Control"] = "no-store"
    if visibility.scope.get() or not notifications.origin():
        return {"available": False}
    return {"available": True, "key": notifications.public_key()}


@app.post("/api/v1/alerts", operation_id="configure_notifications")
def configure_alerts(
    request: Request,
    response: Response,
    payload: notifications.Registration | notifications.Revoke,
):
    """Opt a device into public price notifications. Set enabled to false to revoke."""
    response.headers["Cache-Control"] = "no-store"
    device = sync_store.identity(request, public)
    if isinstance(payload, notifications.Revoke):
        return notifications.revoke(device)
    if not notifications.origin() or visibility.scope.get():
        raise HTTPException(403, "Notifications unavailable for this catalogue")
    return notifications.register(device, payload, current())


mcp_app = None
if os.getenv("PRICESCOUT_MCP") == "1":
    import remote_mcp

    mcp_app = remote_mcp.install(app, public)

app.mount(
    "/", StaticFiles(directory=ROOT / "frontend/build", html=True, check_dir=False)
)
