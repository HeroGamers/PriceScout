from contextlib import contextmanager

import httpx
import pytest

import photos

URL = "https://product-images.nemlig.io/5022850.webp"


@pytest.mark.parametrize(
    "url",
    [
        "http://product-images.nemlig.io/5022850.webp",
        URL + "?token=xyz",
        "https://product-images.nemlig.io@localhost/5022850.webp",
        "https://www.tilbudsugen.dk/_next/image?url=https://other.example/x.jpg&w=640&q=75",
        "https://localhost/5022850.webp",
        "https://imageproxy.wolt.com/assets/../x",
        "https://[",
    ],
)
def test_untrusted_image(url):
    assert not photos.image_host(url)


def test_anonymous_cache(tmp_path, monkeypatch):
    calls = []

    @contextmanager
    def stream(method, url, **kwargs):
        assert not kwargs["follow_redirects"]
        assert not {"referer", "authorization", "cookie"} & {
            k.lower() for k in kwargs["headers"]
        }
        calls.append(url)
        yield httpx.Response(
            200,
            headers={"set-cookie": "id=123"},
            stream=httpx.ByteStream(b"RIFF1234WEBPdata"),
        )

    monkeypatch.setattr(photos, "CACHE", tmp_path)
    monkeypatch.setattr(httpx, "stream", stream)
    photos.download.cache_clear()
    for _ in range(2):
        assert photos.thumbnail(URL) == (b"RIFF1234WEBPdata", "image/webp")
    assert calls == [URL]
    photos.download.cache_clear()


def test_refusal_and_markup(tmp_path, monkeypatch):
    @contextmanager
    def stream(*a, **kw):
        yield httpx.Response(429, headers={"retry-after": "7200"})

    monkeypatch.setattr(photos, "CACHE", tmp_path)
    monkeypatch.setattr(httpx, "stream", stream)
    assert photos.thumbnail("https://imageproxy.wolt.com/assets/a") is None
    assert (tmp_path / "imageproxy.wolt.com.retry").exists()
    assert photos.raster(b"<svg></svg>") is None
