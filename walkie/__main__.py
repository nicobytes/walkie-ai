"""Entry point: ``python -m walkie [--dev|--prod]``."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
from dataclasses import replace
from pathlib import Path

import uvicorn

from walkie import __version__
from walkie.api.app import create_app
from walkie.app import WalkieApp
from walkie.audio.base import AudioIO
from walkie.audio.device import DeviceAudio
from walkie.audio.null import NullAudio
from walkie.audio.stt import MockSTT, MoonshineSTT, STTBackend
from walkie.audio.tts import MockTTS, MoonshineTTS, TTSBackend
from walkie.audio.whisper import WhisperSTT
from walkie.config import Config, ModelSlot, load_config
from walkie.hw.base import InputBackend
from walkie.hw.gpio import GpioInput
from walkie.hw.keyboard import KeyboardInput
from walkie.hw.led import GpioLed, NullLed, StatusLed
from walkie.llm.backend import LLMBackend
from walkie.llm.litert_http import LitertHttpBackend
from walkie.llm.litert_session import LitertSessionBackend
from walkie.llm.llama_cpp import LlamaCppBackend
from walkie.llm.mock import MockBackend
from walkie.llm.onnx_genai import OnnxGenAiBackend

log = logging.getLogger("walkie")

REAL_LLM_BACKENDS = ("litert_http", "litert_session", "onnx_genai", "llama_cpp")


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _config_dir(value: str | None) -> Path:
    if value:
        return Path(value).expanduser().resolve()
    candidate = Path.cwd() / "config"
    if (candidate / "app.yaml").is_file():
        return candidate
    return _repo_root() / "config"


def _env_device(name: str) -> int | str | None:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return None
    raw = value.strip()
    return int(raw) if raw.isdigit() else raw


def _make_io(config: Config) -> tuple[InputBackend, StatusLed]:
    if config.app.input.backend == "keyboard":
        return KeyboardInput(), NullLed()
    if config.app.input.backend == "gpio":
        pins = config.app.gpio
        return (
            GpioInput(
                ptt_pin=pins.ptt,
                model_pin=pins.model,
                lang_pin=pins.lang,
                lang_b_pin=pins.lang_b,
                reset_pin=pins.reset,
            ),
            GpioLed(pin=pins.led),
        )
    raise SystemExit(
        f"input backend {config.app.input.backend!r} is not implemented yet; "
        "use 'keyboard' or 'gpio'"
    )


def _make_llm_backend(config: Config, runtime: str, slot: ModelSlot | None = None) -> LLMBackend:
    if slot is None:
        slot = config.models.get(config.app.default_model)
    max_tokens = config.app.limits.max_answer_tokens
    if runtime == "litert_http":
        return LitertHttpBackend(
            model=slot.model,
            port=config.app.llm_port,
            max_tokens=max_tokens,
            temperature=config.persona.temperature,
        )
    if runtime == "litert_session":
        return LitertSessionBackend(model=slot.model, max_tokens=max_tokens)
    if runtime == "onnx_genai":
        return OnnxGenAiBackend(
            model=slot.model,
            max_tokens=max_tokens,
            temperature=config.persona.temperature,
        )
    if runtime == "llama_cpp":
        model = os.environ.get("WALKIE_LLAMA_MODEL", slot.id)
        port = int(os.environ.get("WALKIE_LLAMA_PORT", str(config.app.llm_port + 1)))
        return LlamaCppBackend(
            model=model,
            port=port,
            max_tokens=max_tokens,
            temperature=config.persona.temperature,
        )
    raise SystemExit(f"unsupported LLM runtime {runtime!r}")


def _build_real_app(config: Config, runtime: str = "litert_http") -> WalkieApp:
    input_backend, led = _make_io(config)
    slot = config.models.get(config.app.default_model)

    def factory(next_slot: ModelSlot) -> LLMBackend:
        return _make_llm_backend(config, runtime, next_slot)

    llm = factory(slot)

    audio: AudioIO
    if config.app.audio.backend == "device":
        audio = DeviceAudio(
            sample_rate=config.app.audio.sample_rate,
            input_device=_env_device("WALKIE_INPUT_DEVICE"),
            output_device=_env_device("WALKIE_OUTPUT_DEVICE"),
        )
    elif config.app.audio.backend == "null":
        audio = NullAudio(sample_rate=config.app.audio.sample_rate)
    else:
        raise SystemExit(f"audio backend {config.app.audio.backend!r} is not implemented (M1)")

    stt: STTBackend
    if config.app.stt_config.backend == "whisper":
        stt = WhisperSTT(
            model_size=config.app.stt_config.model,
            compute_type=config.app.stt_config.compute_type,
            beam_size=config.app.stt_config.beam_size,
        )
    else:
        stt = MoonshineSTT(
            languages=tuple(lang.stt for lang in config.app.languages),
            keyterms={lang.code: lang.keyterms for lang in config.app.languages},
        )
    tts: TTSBackend = MoonshineTTS(
        voices={lang.code: lang.tts for lang in config.app.languages},
        voice_ids={lang.code: lang.voice for lang in config.app.languages if lang.voice},
        sample_rate=config.app.audio.sample_rate,
        speed=config.app.audio.tts_speed,
    )

    return WalkieApp(
        config.app,
        config.models,
        config.persona,
        input_backend=input_backend,
        audio=audio,
        stt=stt,
        tts=tts,
        llm=llm,
        led=led,
        backend_factory=factory,
    )


def build_app(config: Config, backend: str | None) -> WalkieApp:
    """Wire the application from config and the ``--backend`` override.

    ``--backend mock`` forces the fully mocked dev loop; one of the real
    runtimes wires that LLM backend, Moonshine STT/TTS and the audio device
    configured in ``app.yaml``.
    """
    requested = config.app.llm_backend if backend in (None, "config") else backend
    if requested in REAL_LLM_BACKENDS:
        return _build_real_app(config, requested)
    if requested != "mock":
        raise SystemExit(
            f"LLM backend {requested!r} is not supported: use 'mock', 'config' or one "
            f"of {sorted(REAL_LLM_BACKENDS)}"
        )

    input_backend, led = _make_io(config)
    return WalkieApp(
        config.app,
        config.models,
        config.persona,
        input_backend=input_backend,
        audio=NullAudio(sample_rate=config.app.audio.sample_rate),
        stt=MockSTT(),
        tts=MockTTS(sample_rate=config.app.audio.sample_rate),
        llm=MockBackend(),
        led=led,
    )


def _panel_dist_dir() -> Path | None:
    for candidate in (
        _repo_root() / "panel" / "dist" / "browser",
        _repo_root() / "panel" / "dist",
    ):
        if (candidate / "index.html").is_file():
            return candidate
    return None


def _start_panel(app: WalkieApp, host: str, port: int) -> threading.Thread:
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(app.snapshot, app.submit, static_dir=_panel_dist_dir()),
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
        choices=["mock", "config", *REAL_LLM_BACKENDS],
        default=None,
        help="override llm.backend; 'mock' for keyboard/tests, 'config' uses app.yaml",
    )
    parser.add_argument("--config-dir", default=None, help="directory with app/models/persona yaml")
    parser.add_argument(
        "--slot", default=None, help="override llm.default_model slot id (e.g. phi4-mini)"
    )
    parser.add_argument("--no-panel", action="store_true", help="do not start the LAN panel")
    parser.add_argument("--port", type=int, default=None, help="override panel HTTP port")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    config = load_config(_config_dir(args.config_dir))
    if args.slot is not None:
        config.models.get(args.slot)
        config = replace(config, app=replace(config.app, default_model=args.slot))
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
    finally:
        app.llm.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
