"""Minimal FastAPI app for the LAN admin panel.

The panel is an instrument, not the product: the walkie keeps working with the
panel disabled. It exposes the live state, a snapshot SSE stream and a button
pad endpoint that injects the same ``InputEvent``s as the physical buttons.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from walkie import __version__
from walkie.hw.base import EVENT_KINDS, InputEvent


class InputRequest(BaseModel):
    kind: str


def create_app(
    state_provider: Callable[[], dict[str, Any]],
    submit_input: Callable[[InputEvent], None] | None = None,
    *,
    poll_interval_s: float = 0.25,
    static_dir: Path | None = None,
) -> FastAPI:
    app = FastAPI(title="walkie-ai panel", version=__version__, docs_url=None, redoc_url=None)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/state")
    def state() -> dict[str, Any]:
        return state_provider()

    @app.post("/api/input")
    def input_event(payload: InputRequest) -> dict[str, str]:
        if submit_input is None:
            raise HTTPException(status_code=503, detail="input is disabled")
        if payload.kind not in EVENT_KINDS:
            raise HTTPException(status_code=400, detail=f"unknown input kind: {payload.kind}")
        submit_input(InputEvent(payload.kind))
        return {"status": "accepted", "kind": payload.kind}

    @app.get("/api/events")
    async def events() -> StreamingResponse:
        async def stream() -> AsyncIterator[str]:
            previous: str | None = None
            idle_ticks = 0
            while True:
                snapshot = state_provider()
                encoded = json.dumps(snapshot, ensure_ascii=False)
                if encoded != previous:
                    previous = encoded
                    idle_ticks = 0
                    yield f"data: {encoded}\n\n"
                else:
                    idle_ticks += 1
                    if idle_ticks >= 20:
                        idle_ticks = 0
                        yield ": keep-alive\n\n"
                await asyncio.sleep(poll_interval_s)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    if static_dir is not None and (static_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="panel")

    return app
