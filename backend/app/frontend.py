"""Serving the Sprechly single-page app (repository ./frontend, next to ./backend).

``/`` is the app for a logged-in learner and the public home page for everyone else;
``/about`` and ``/faq`` are public too. ``/login`` (login and invite-only
registration) sends a logged-in visitor back to ``/``.
"""

import mimetypes
import os
from collections.abc import Awaitable, Callable

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from app.api.deps import DbSession, OptionalLearner


def _frontend_dir() -> str | None:
    candidates = [
        os.environ.get("FRONTEND_DIR", ""),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend")),
        os.path.abspath(os.path.join(os.getcwd(), "frontend")),
    ]
    return next((d for d in candidates if d and os.path.exists(d)), None)


# Public pages before login: path → file in frontend/.
PUBLIC_PAGES = {"/about": "about.html", "/faq": "faq.html"}

# Python's MIME table comes from the Windows registry there, which often maps .js to
# text/plain; with `nosniff` the browser then refuses every ES module. Pin the types.
_STATIC_TYPES = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".json": "application/json",
}


def _pin_static_types() -> None:
    for extension, media_type in _STATIC_TYPES.items():
        mimetypes.add_type(media_type, extension)


def mount_frontend(app: FastAPI) -> None:
    frontend_dir = _frontend_dir()
    if not frontend_dir:
        return
    _pin_static_types()
    for name in ("static", "css", "js"):
        directory = os.path.join(frontend_dir, name)
        if os.path.exists(directory):
            app.mount(f"/{name}", StaticFiles(directory=directory), name=name)

    @app.get("/", include_in_schema=False)
    async def serve_index(learner: OptionalLearner, db: DbSession) -> Response:
        await db.rollback()  # end the read
        page = "index.html" if learner is not None else "home.html"
        return FileResponse(os.path.join(frontend_dir, page))

    @app.get("/login", include_in_schema=False)
    async def serve_login(learner: OptionalLearner, db: DbSession) -> Response:
        await db.rollback()
        if learner is not None:
            return RedirectResponse("/", status_code=303)
        return FileResponse(os.path.join(frontend_dir, "login.html"))

    for path, filename in PUBLIC_PAGES.items():
        app.add_api_route(
            path, _static_page(os.path.join(frontend_dir, filename)), methods=["GET"], include_in_schema=False
        )


def _static_page(file_path: str) -> Callable[[], Awaitable[FileResponse]]:
    async def serve_page() -> FileResponse:
        return FileResponse(file_path)

    return serve_page
