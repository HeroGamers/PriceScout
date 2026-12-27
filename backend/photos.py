"""Anonymous, bounded thumbnail reads from known catalogue image servers."""

import re
import time
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore, Lock
from urllib.parse import parse_qs, urlsplit

import httpx

from sources.cache import retry_after, save

CACHE = Path(__file__).resolve().parents[1] / "data/photos"
MAX_BYTES = 384 * 1024
PATHS = {
    "product-images.nemlig.io": r"/[0-9]+\.webp",
    "digitalassets.sallinggroup.com": r"/image/upload/[a-zA-Z0-9_,:/.-]+",
    "rema-product-images.digital.rema1000.dk": r"/\d+/[\w.-]+\.webp",
    "imageproxy.wolt.com": r"/assets/[a-zA-Z0-9_-]+",
    "dagrofa-dam.s3.eu-central-1.amazonaws.com": r"/PROD/\d+x\d+/[\w.-]+",
    "assetsv4.aarstiderne.com": r"/product/[\w.-]+",
    "productimages.motatos.com": r"/[\w./%-]+",
    "www.lidl.dk": r"/assets/[\w.-]+",
    "www.tilbudsugen.dk": "/_next/image",
}
locks = {host: Lock() for host in PATHS}
slots = BoundedSemaphore(8)
next_read = defaultdict(float)


def image_host(url):
    if (
        not url
        or len(url) > 512
        or ".." in url
        or "\\" in url
        or not url.startswith("https://")
    ):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    host = parts.netloc
    if host not in PATHS or parts.fragment or not re.fullmatch(PATHS[host], parts.path):
        return None
    if host == "www.tilbudsugen.dk":
        params = parse_qs(parts.query, keep_blank_values=True)
        if (
            set(params) != {"url", "w", "q"}
            or params["w"] != ["640"]
            or params["q"] != ["75"]
            or len(params["url"]) != 1
            or not re.fullmatch(
                r"https://static\.tilbudsugen\.dk/1st-retail/[\w/.-]+\.jpg",
                params["url"][0],
            )
        ):
            return None
    elif parts.query:
        return None
    return host


def raster(raw):
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


@lru_cache(maxsize=256)
def download(host, url, day):
    # A new client per miss means no cookie jar shared across requests.
    pause = CACHE / (host + ".retry")
    if pause.exists() and float(pause.read_text()) > time.time():
        return None
    wait = next_read[host] - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    next_read[host] = time.monotonic() + 0.5
    with httpx.stream(
        "GET",
        url,
        timeout=4,
        follow_redirects=False,
        headers={
            "Accept": "image/webp,image/png,image/jpeg",
            "Accept-Encoding": "identity",
            "User-Agent": "PriceScout",
        },
    ) as response:
        if response.status_code in {403, 429, 503}:
            save(pause, str(retry_after(response)))
        if (
            response.status_code != 200
            or response.headers.get("content-encoding", "identity") != "identity"
        ):
            return None
        raw = bytearray()
        for block in response.iter_raw():
            if len(raw) + len(block) > MAX_BYTES:
                return None
            raw.extend(block)
        mime = raster(raw)
        if mime:
            return bytes(raw), mime
    return None


def thumbnail(url):
    host = image_host(url)
    if not host or not slots.acquire(blocking=False):
        return None
    try:
        with locks[host]:
            return download(host, url, int(time.time() // 86400))
    except (ValueError, httpx.HTTPError, OSError):
        return None
    finally:
        slots.release()
