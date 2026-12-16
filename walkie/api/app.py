"""Minimal FastAPI app for the LAN admin panel (read-only in M0).

The panel is an instrument, not the product: the walkie keeps working with the
panel disabled. The Angular front end is scaffolded in M1.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI

from walkie import __version__


def create_app(state_provider: Callable[[], dict[str, Any]]) -> FastAPI:
    app = FastAPI(title="walkie-ai panel", version=__version__, docs_url=None, redoc_url=None)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/state")
    def state() -> dict[str, Any]:
        return state_provider()

    return app
