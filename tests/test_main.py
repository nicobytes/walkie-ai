from __future__ import annotations

from pathlib import Path

from walkie.__main__ import build_app
from walkie.audio.device import DeviceAudio
from walkie.config import load_config
from walkie.llm.litert_http import LitertHttpBackend
from walkie.llm.mock import MockBackend

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def test_build_app_mock_wires_only_mocks():
    config = load_config(CONFIG_DIR)
    app = build_app(config, "mock")
    assert isinstance(app.llm, MockBackend)
    assert app.audio.name == "null"
    assert app.stt.name == "mock"
    assert app.tts.name == "mock"


def test_build_app_litert_http_wires_real_backends():
    config = load_config(CONFIG_DIR)
    app = build_app(config, "litert_http")
    assert isinstance(app.llm, LitertHttpBackend)
    assert app.llm.model == config.models.get(config.app.default_model).model
    assert app.llm.port == config.app.llm_port
    assert isinstance(app.audio, DeviceAudio)
    assert app.stt.name == "moonshine"
    assert app.tts.name == "moonshine"


def test_build_app_config_uses_app_yaml():
    config = load_config(CONFIG_DIR)
    app = build_app(config, "config")
    assert isinstance(app.llm, LitertHttpBackend)
