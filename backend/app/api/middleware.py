"""HTTP middleware: cross-site request guard, security headers and caching rules."""

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from app.api.live_access import same_origin

_PAGES = frozenset({"/", "/login", "/about", "/faq"})
_PAGE_PREFIXES = ("/static", "/css", "/js", "/favicon")
_PAGE_CSP = (
    "default-src 'self' https://cdn.jsdelivr.net data: blob:; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com data:; "
    "connect-src 'self' ws: wss: https://cdn.jsdelivr.net https://*.livekit.cloud https://*.production.livekit.cloud https://livekit.cloud blob: data:; "
    "media-src 'self' blob: data:; "
    "img-src 'self' data: blob:;"
)
_API_CSP = "default-src 'self'; object-src 'none'; base-uri 'self'"


_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


async def security_headers_middleware(request: Request, call_next) -> Response:  # noqa: ANN001
    # The login cookie is SameSite=Lax; refusing writes from another site's page as well
    # means no other site can act for a logged-in learner (browsers send Origin on these).
    if request.method in _UNSAFE_METHODS and not same_origin(request, required=False):
        response: Response = JSONResponse({"detail": "Cross-site request refused."}, status_code=403)
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "0"
    if request.url.path in _PAGES or request.url.path.startswith(_PAGE_PREFIXES):
        # Always revalidate (cheap 304 via ETag): without this the browser guesses a
        # freshness lifetime and can run a mix of old and new modules after an update.
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Content-Security-Policy"] = _PAGE_CSP
    else:
        response.headers["Content-Security-Policy"] = _API_CSP
    return response
