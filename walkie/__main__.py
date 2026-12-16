"""Entry point: ``python -m walkie [--dev|--prod]``."""

from __future__ import annotations

import argparse
import logging
import sys
import threading
from pathlib import Path

import uvicorn

from walkie import __version__
from walkie.api.app import create_app
from walkie.app import WalkieApp
from walkie.audio.null import NullAudio
from walkie.audio.stt import MockSTT
from walkie.audio.tts import MockTTS
from walkie.config import Config, load_config
from walkie.hw.keyboard import KeyboardInput
from walkie.llm.mock import MockBackend

log = logging.getLogger("walkie")


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _config_dir(value: str | None) -> Path:
    if value:
        return Path(value).expanduser().resolve()
    candidate = Path.cwd() / "config"
    if (candidate / "app.yaml").is_file():
        return candidate
    return _repo_root() / "config"


def build_app(config: Config, backend: str | None) -> WalkieApp:
    """Wire the application for mock mode.

    Real backends are wired here as they land: litert_http (M1), device audio
    (M1/M4), gpio input (M4), model manager (M5).
    """
    llm_backend = "mock" if backend == "mock" else config.app.llm_backend
    if llm_backend != "mock":
        raise SystemExit(
            f"LLM backend {llm_backend!r} is not implemented yet: mock works today; "
            "litert_http lands in M1 and session/onnx backends in M3."
        )
    if config.app.audio.backend != "null":
        raise SystemExit(f"audio backend {config.app.audio.backend!r} is not implemented yet (M1)")
    if config.app.input.backend != "keyboard":
        raise SystemExit(
            f"input backend {config.app.input.backend!r} is not implemented yet (M1/M4)"
        )

    return WalkieApp(
        config.app,
        config.models,
        config.persona,
        input_backend=KeyboardInput(),
        audio=NullAudio(sample_rate=config.app.audio.sample_rate),
        stt=MockSTT(),
        tts=MockTTS(sample_rate=config.app.audio.sample_rate),
        llm=MockBackend(),
    )


def _start_panel(app: WalkieApp, host: str, port: int) -> threading.Thread:
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(app.snapshot),
            host=host,
            port=port,
            log_level="warning",
            access_log=False,
        )
    )

    def serve() -> None:
        try:
            server.run()
        except Exception as exc:  # pragma: no cover - dev convenience
            log.warning("panel could not start on %s:%d: %s", host, port, exc)

    thread = threading.Thread(target=serve, name="panel", daemon=True)
    thread.start()
    return thread


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="walkie",
        description="Screenless offline walkie-talkie daemon",
    )
    parser.add_argument("--version", action="version", version=f"walkie-ai {__version__}")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dev", action="store_true", help="local development (panel on)")
    mode.add_argument("--prod", action="store_true", help="appliance mode (panel off)")
    parser.add_argument(
        "--backend",
        choices=["mock"],
        default=None,
        help="override llm.backend; mock is the only implemented backend in M0",
    )
    parser.add_argument("--config-dir", default=None, help="directory with app/models/persona yaml")
    parser.add_argument("--no-panel", action="store_true", help="do not start the LAN panel")
    parser.add_argument("--port", type=int, default=None, help="override panel HTTP port")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    config = load_config(_config_dir(args.config_dir))
    app = build_app(config, args.backend)

    panel_on = config.app.panel.enabled and not args.prod and not args.no_panel
    if panel_on:
        host = "127.0.0.1" if args.dev else config.app.panel.host
        port = args.port if args.port is not None else config.app.panel.port
        if not 1 <= port <= 65535:
            raise SystemExit(f"invalid --port {port}: must be between 1 and 65535")
        _start_panel(app, host, port)
        log.info("panel: http://%s:%d/api/state", host, port)

    if args.dev:
        log.info("keys: SPACE start/stop PTT | m model | l language | r reset | q quit")

    try:
        app.run()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
