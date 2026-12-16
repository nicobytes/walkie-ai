import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from walkie.config import ConfigError, load_config

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = REPO_ROOT / "config"


def _copy_config(tmp_path: Path) -> Path:
    target = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, target)
    return target


def _edit_yaml(path: Path, mutate: Callable[[dict[str, Any]], None]) -> None:
    data = cast(dict[str, Any], yaml.safe_load(path.read_text(encoding="utf-8")))
    mutate(data)
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


def test_real_config_loads():
    config = load_config(CONFIG_DIR)
    assert [lang.code for lang in config.app.languages] == ["es", "en"]
    assert config.app.default_language == "es"
    assert config.app.default_model == "gemma4-e2b"
    assert config.models.get("gemma4-e2b").runtime == "litert_http"
    assert len(config.models.slots) == 1
    assert config.app.stt_config.backend == "whisper"
    assert config.app.stt_config.model == "small"
    assert config.persona.id == "walkie-companion"
    assert config.app.gpio.ptt == 17
    assert config.app.gpio.lang == 22
    assert config.app.gpio.lang_b == 24
    assert config.app.panel.port == 8765
    assert config.app.languages[0].voice == "kokoro_em_alex"
    assert config.app.languages[0].keyterms == ()
    assert config.app.audio.tts_speed == 1.0


def test_unknown_default_model_is_rejected(tmp_path: Path) -> None:
    config_dir = _copy_config(tmp_path)

    def mutate(data: dict[str, Any]) -> None:
        data["llm"]["default_model"] = "does-not-exist"

    _edit_yaml(config_dir / "app.yaml", mutate)
    with pytest.raises(ConfigError, match="not defined in models.yaml"):
        load_config(config_dir)


def test_duplicate_model_slot_is_rejected(tmp_path: Path) -> None:
    config_dir = _copy_config(tmp_path)

    def mutate(data: dict[str, Any]) -> None:
        slots = cast(list[dict[str, Any]], data["slots"])
        slots.append(dict(slots[0]))

    _edit_yaml(config_dir / "models.yaml", mutate)
    with pytest.raises(ConfigError, match="duplicate model slot"):
        load_config(config_dir)


def test_invalid_llm_backend_is_rejected(tmp_path: Path) -> None:
    config_dir = _copy_config(tmp_path)

    def mutate(data: dict[str, Any]) -> None:
        data["llm"]["backend"] = "gpt-in-the-cloud"

    _edit_yaml(config_dir / "app.yaml", mutate)
    with pytest.raises(ConfigError, match="llm.backend"):
        load_config(config_dir)


def test_missing_languages_is_rejected(tmp_path: Path) -> None:
    config_dir = _copy_config(tmp_path)

    def mutate(data: dict[str, Any]) -> None:
        data.pop("languages")

    _edit_yaml(config_dir / "app.yaml", mutate)
    with pytest.raises(ConfigError, match="languages"):
        load_config(config_dir)


def test_invalid_panel_port_is_rejected(tmp_path: Path) -> None:
    config_dir = _copy_config(tmp_path)

    def mutate(data: dict[str, Any]) -> None:
        data["panel"]["port"] = 70000

    _edit_yaml(config_dir / "app.yaml", mutate)
    with pytest.raises(ConfigError, match="panel.port"):
        load_config(config_dir)


def test_invalid_model_color_is_rejected(tmp_path: Path) -> None:
    config_dir = _copy_config(tmp_path)

    def mutate(data: dict[str, Any]) -> None:
        data["slots"][0]["color"] = "green"

    _edit_yaml(config_dir / "models.yaml", mutate)
    with pytest.raises(ConfigError, match="color"):
        load_config(config_dir)
