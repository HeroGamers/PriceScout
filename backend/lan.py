"""Small Windows-only WSL bridge. Bind an explicit private IPv4 subnet."""

import sys
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Interface, ip_address
from urllib.parse import unquote, urlsplit

POST_PATHS = {
    "/api/v1/checks",
    "/api/v1/offers/batch",
    "/api/v1/baskets/quote",
    "/api/v1/baskets/plan",
    "/api/v1/comparisons",
}
PORT = 8767


class Proxy(BaseHTTPRequestHandler):
    timeout = 35
    interface: IPv4Interface

    def log_request(self, code="-", size="-"):
        # URL parameters can contain shopping queries or barcode numbers.
        pass

    def do_GET(self):
        self.forward("GET")

    def do_POST(self):
        self.forward("POST")

    def forward(self, method):
        if ip_address(self.client_address[0]) not in self.interface.network:
            self.send_error(403)
            return
        host = f"{self.interface.ip}:{PORT}"
        if self.headers.get("Host") != host:
            self.send_error(403)
            return
        if (
            not self.path.startswith("/")
            or self.path.startswith("//")
            or "\\" in self.path
        ):
            self.send_error(400)
            return
        # Never offer a password form over the plaintext Wi-Fi bridge.
        if unquote(urlsplit(self.path).path).rstrip("/") in {"/login", "/logout"}:
            self.send_error(404)
            return
        outgoing = {}
        if "Sec-Fetch-Site" in self.headers:
            outgoing["Sec-Fetch-Site"] = self.headers["Sec-Fetch-Site"]
        payload = None
        if method == "POST":
            if (
                urlsplit(self.path).path not in POST_PATHS
                or self.headers.get("Origin", f"http://{host}") != f"http://{host}"
            ):
                self.send_error(403)
                return
            if (
                self.headers.get_content_type() != "application/json"
                or "Transfer-Encoding" in self.headers
            ):
                self.send_error(415)
                return
            length = self.headers.get("Content-Length", "")
            if (
                not length.isascii()
                or not length.isdigit()
                or len(length) > 5
                or not 1 <= int(length) <= 65536
            ):
                self.send_error(413)
                return
            payload = self.rfile.read(int(length))
            if len(payload) != int(length):
                self.send_error(400)
                return
            outgoing["Content-Type"] = "application/json"
        elif "If-None-Match" in self.headers:
            outgoing["If-None-Match"] = self.headers["If-None-Match"]
        connection = HTTPConnection("127.0.0.1", 8765, timeout=30)
        try:
            connection.request(method, self.path, body=payload, headers=outgoing)
            result = connection.getresponse()
            body = result.read()
        except (OSError, HTTPException):
            self.send_error(503)
            return
        finally:
            connection.close()
        self.send_response(result.status)
        for key in [
            "Content-Type",
            "Content-Encoding",
            "Content-Disposition",
            "Cache-Control",
            "Content-Security-Policy",
            "Permissions-Policy",
            "Referrer-Policy",
            "X-Content-Type-Options",
            "Cross-Origin-Resource-Policy",
            "ETag",
            "Retry-After",
        ]:
            value = result.getheader(key)
            if value:
                self.send_header(key, value)
        if result.status != 304:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                return


if __name__ == "__main__":
    interface = IPv4Interface(sys.argv[1])
    if (
        not interface.ip.is_private
        or interface.ip.is_loopback
        or interface.ip.is_unspecified
        or interface.network.prefixlen < 24
    ):
        raise ValueError("Provide private LAN IP/24")
    Proxy.interface = interface
    ThreadingHTTPServer((str(interface.ip), PORT), Proxy).serve_forever()
