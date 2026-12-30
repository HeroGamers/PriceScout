"""Stateless MCP endpoint behind the public API's existing edge middleware."""

from mcp.server.transport_security import TransportSecuritySettings
from starlette.datastructures import Headers
from starlette.responses import Response
from starlette.routing import Route

from agent import remote, server


def install(app, origin: str):
    if not origin:
        raise ValueError("Remote MCP requires PRICESCOUT_PUBLIC_ORIGIN")
    http = server.streamable_http_app(
        stateless_http=True,
        json_response=True,
        max_request_body_size=65536,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[origin.removeprefix("https://")],
            allowed_origins=[origin],
        ),
    )

    class Endpoint:
        async def __call__(self, scope, receive, send):
            if scope["method"] != "POST":
                await Response(status_code=405, headers={"Allow": "POST"})(
                    scope, receive, send
                )
                return
            token = remote.set((app, origin, Headers(scope=scope)))
            try:
                await http(scope, receive, send)
            finally:
                remote.reset(token)

    app.router.routes.append(Route("/mcp", Endpoint()))
    return http
