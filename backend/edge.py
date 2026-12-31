"""Opt-in policy for a single loopback origin behind Cloudflare Tunnel."""

import hashlib
import logging
import os
import re
import time
from collections import OrderedDict
from datetime import datetime, timedelta
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

import httpx
from fastapi import Request, Response

from snapshot import lite

ZONE = ZoneInfo("Europe/Copenhagen")
IMMUTABLE = "public, max-age=31536000, immutable"


def public_origin(value: str) -> str:
    if value and not re.fullmatch(r"https://(?:[a-z0-9-]+\.)+[a-z]{2,63}", value):
        raise ValueError(
            "PRICESCOUT_PUBLIC_ORIGIN must be an HTTPS origin without a path"
        )
    return value


@lru_cache(maxsize=2)
def _archive(source: Path, generation: tuple[int, int, int]) -> str:
    # Publishers replace files atomically. Hash and store the very same bytes
    # even if a new release lands during this read.
    contents = source.read_bytes()
    version = hashlib.sha256(contents).hexdigest()
    directory = source.parent / "published"
    directory.mkdir(exist_ok=True)
    target = directory / f"{version}.gz"
    if not target.exists():
        with NamedTemporaryFile(dir=directory, delete_on_close=False) as tmp:
            tmp.write(contents)
            tmp.close()
            Path(tmp.name).replace(target)
    return version


def manifest(path: Path, origin: str):
    source = lite(path)
    stat = source.stat()
    version = _archive(source, (stat.st_ino, stat.st_mtime_ns, stat.st_size))
    return {
        "market": "dk",
        "shareOrigin": origin,
        "catalogueETag": f'"{version}"',
        "catalog": f"/catalog/dk/{version}.json",
    }


def budget(path: str) -> tuple[str, int, int]:
    if path == "/mcp":
        return "mcp", 60, 60
    if path == "/api/v1/baskets/live":
        return "shopping", 60, 60
    if path == "/api/v1/alerts":
        return "alerts", 20, 60
    if path == "/api/v1/checks":
        return "check", 10, 60
    if path == "/api/v1/baskets/plan":
        return "plan", 15, 60
    if path in {"/api/v1/baskets/quote", "/api/v1/offers/batch", "/api/v1/comparisons"}:
        return "batch", 30, 60
    if path in {"/api/v1/catalog", "/offline.html"} or path.startswith("/catalog/"):
        return "export", 30, 3600
    if path.startswith("/api/v1/photos/"):
        return "photo", 300, 60
    if path.startswith("/api/"):
        return "api", 120, 60
    return "static", 600, 60


class Limits:
    """Bounded fixed windows for requests that actually reach this worker."""

    def __init__(self):
        self.windows = OrderedDict()

    def retry_after(self, client: str, path: str, now: int) -> int:
        bucket, limit, seconds = budget(path.rstrip("/"))
        key = (hash(client), bucket)
        end, count = self.windows.pop(key, (0, 0))
        if now >= end:
            end, count = now + seconds, 0
        self.windows[key] = end, count + 1
        if len(self.windows) > 20000:
            self.windows.popitem(last=False)
        return end - now if count >= limit else 0


limits = Limits()


def guard(request: Request, origin: str) -> Response | None:
    def reject(status, **extra):
        return Response(
            status_code=status, headers={"Cache-Control": "no-store", **extra}
        )

    if (
        not request.client
        or request.client.host != "127.0.0.1"
        or request.headers.get("host") != origin.removeprefix("https://")
    ):
        return reject(403)
    try:
        client = str(ip_address(request.headers.get("cf-connecting-ip", "")))
    except ValueError:
        return reject(403)
    if request.method == "POST":
        if request.headers.get("origin", origin) != origin:
            return reject(403)
        accepted = {"application/json"}
        if request.url.path in {"/login", "/logout"}:
            accepted.add("application/x-www-form-urlencoded")
        if request.headers.get("content-type", "").split(";")[0] not in accepted:
            return reject(415)
        size = request.headers.get("content-length", "")
        if (
            "transfer-encoding" in request.headers
            or not re.fullmatch(r"[0-9]{1,6}", size)
            or int(size) > 65536
        ):
            return reject(413)
    retry = limits.retry_after(client, request.url.path, int(time.monotonic()))
    if retry:
        return reject(429, **{"Retry-After": str(retry)})
    return None


def cache(request: Request, response: Response, now: datetime):
    path = request.url.path
    headers = response.headers
    headers["Cache-Control"] = "no-store"
    if (
        request.method not in {"GET", "HEAD"}
        or response.status_code not in {200, 304}
        or "set-cookie" in headers
        or "authorization" in request.headers
    ):
        return
    if path.startswith(("/_app/immutable/", "/catalog/dk/")):
        headers["Cache-Control"] = IMMUTABLE
        return
    ttl = 0
    if path in {"/", "/index.html", "/api/v1/catalog"}:
        ttl = 300
    elif path in {"/api/v1/info", "/api/v1/catalog/manifest"}:
        ttl = 60
    elif path in {"/api/v1/stores", "/api/v1/categories"}:
        ttl = 21600
    elif path in {"/api/v1/deals", "/api/v1/upcoming"} or re.fullmatch(
        r"/api/v1/(?:items|products|barcodes)/[^/]+", path
    ):
        ttl = 900
    elif re.fullmatch(r"/api/v1/items/[^/]+/history", path):
        ttl = 3600
    elif path.startswith("/api/v1/photos/"):
        headers["Cache-Control"] = "private, max-age=3600"
        return
    if ttl:
        midnight = (now + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        ttl = min(ttl, int(midnight.timestamp() - now.timestamp()))
        if ttl > 0:
            headers["Cache-Control"] = "no-cache"
            headers["Cloudflare-CDN-Cache-Control"] = (
                f"public, max-age={ttl}, must-revalidate"
            )


def after_publish(path: Path):
    """Optionally warm the archive and invalidate only stable URLs after a live import."""
    origin = os.getenv("PRICESCOUT_PURGE_ORIGIN")
    if not origin:
        return
    try:
        public_origin(origin)
        manifest(path, origin)
        zone = os.environ["PRICESCOUT_ZONE_ID"]
        if not re.fullmatch("[a-f0-9]{32}", zone):
            raise ValueError("Invalid zone")
        token = Path(os.environ["PRICESCOUT_PURGE_TOKEN_FILE"]).read_text().strip()
        urls = [
            origin + suffix
            for suffix in (
                "/api/v1/info",
                "/api/v1/catalog/manifest",
                "/api/v1/catalog",
                "/api/v1/catalog?compact=true",
                "/api/v1/deals",
                "/api/v1/upcoming",
                "/api/v1/stores",
                "/api/v1/categories",
            )
        ]
        response = httpx.post(
            f"https://api.cloudflare.com/client/v4/zones/{zone}/purge_cache",
            headers={"Authorization": f"Bearer {token}"},
            json={"files": urls},
            timeout=10,
        )
        if response.raise_for_status().json().get("success") is not True:
            raise ValueError("Purge failed")
    except (OSError, KeyError, ValueError, AttributeError, httpx.HTTPError):
        logging.getLogger(__name__).warning(
            "Catalogue published. Cloudflare purge failed, relying on cache expiry."
        )
