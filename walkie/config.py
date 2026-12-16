"""Configuration loading and validation for walkie-ai.

All runtime behaviour is driven by YAML files in ``config/`` so the daemon can
be tested in mock mode on a laptop and deployed unchanged to the Pi.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import yaml

from walkie.persona import Persona, load_persona

VALID_AUDIO_BACKENDS = {"null", "device"}
VALID_INPUT_BACKENDS = {"keyboard", "web", "gpio"}
VALID_LLM_BACKENDS = {"mock", "litert_http", "litert_session", "onnx_genai", "llama_cpp"}
VALID_STT_BACKENDS = {"moonshine", "whisper"}
VALID_SPEED_CLASSES = {"fast", "normal", "deep"}


class ConfigError(ValueError):
    """Raised when a config file is missing a field or has an invalid value."""


@dataclass(frozen=True)
class LanguageConfig:
    code: str
    stt: str
    tts: str
    default: bool = False
    voice: str | None = None
    keyterms: tuple[str, ...] = ()


@dataclass(frozen=True)
class Limits:
    max_answer_tokens: int = 150
    first_audio_target_s: float = 3.0
    history_turns: int = 4


@dataclass(frozen=True)
class AudioConfig:
    backend: str = "null"
    sample_rate: int = 16000
    tts_speed: float = 1.0


@dataclass(frozen=True)
class InputConfig:
    backend: str = "keyboard"


@dataclass(frozen=True)
class SttConfig:
    backend: str = "moonshine"
    model: str = "small"
    compute_type: str = "int8"
    beam_size: int = 1


@dataclass(frozen=True)
class PanelConfig:
    enabled: bool = True
    host: str = "127.0.0.1"
    port: int = 8765


@dataclass(frozen=True)
class GpioConfig:
    ptt: int = 17
    model: int = 27
    lang: int = 22
    lang_b: int = 24
    reset: int = 5
    led: int = 18


@dataclass(frozen=True)
class AppConfig:
    languages: tuple[LanguageConfig, ...]
    default_language: str
    limits: Limits
    audio: AudioConfig
    input: InputConfig
    stt_config: SttConfig
    panel: PanelConfig
    gpio: GpioConfig
    llm_backend: str
    default_model: str
    llm_port: int = 9391


@dataclass(frozen=True)
class ModelSlot:
    id: str
    runtime: str
    model: str
    size_gb: float
    speed_class: str
    color: str
    warm: bool = False


@dataclass(frozen=True)
class ModelsConfig:
    slots: tuple[ModelSlot, ...]

    def get(self, slot_id: str) -> ModelSlot:
        for slot in self.slots:
            if slot.id == slot_id:
                return slot
        raise ConfigError(f"Unknown model slot: {slot_id!r}")


@dataclass(frozen=True)
class Config:
    app: AppConfig
    models: ModelsConfig
    persona: Persona
    config_dir: Path


def _as_dict(value: object, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{where} must be a mapping")
    raw = cast(dict[object, Any], value)
    return {str(key): item for key, item in raw.items()}


def _as_list(value: object, where: str) -> list[object]:
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{where} must be a non-empty list")
    return cast(list[object], value)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"Missing config file: {path}")
    try:
        data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {path}: {exc}") from exc
    return _as_dict(data, str(path))


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    value: Any = mapping.get(key)
    if value is None or value == "":
        raise ConfigError(f"{where}: missing required key {key!r}")
    return value


def _mapping(data: dict[str, Any], key: str) -> dict[str, Any]:
    value: Any = data.get(key)
    if value is None:
        return {}
    return _as_dict(value, repr(key))


def load_app(path: Path) -> AppConfig:
    path = Path(path)
    data = _read_yaml(path)

    raw_languages = _as_list(_require(data, "languages", str(path)), f"{path}: 'languages'")
    languages: list[LanguageConfig] = []
    seen_codes: set[str] = set()
    for entry in raw_languages:
        where = f"{path}:languages"
        raw = _as_dict(entry, f"{path}: each language")
        code = str(_require(raw, "code", where))
        if code in seen_codes:
            raise ConfigError(f"{path}: duplicate language {code!r}")
        seen_codes.add(code)
        raw_voice = raw.get("voice")
        voice = str(raw_voice).strip() if raw_voice not in (None, "") else None
        raw_keyterms = raw.get("keyterms", [])
        if not isinstance(raw_keyterms, list):
            raise ConfigError(f"{where}: keyterms must be a list of strings")
        keyterms: list[str] = []
        for item in cast(list[object], raw_keyterms):
            if not isinstance(item, str) or not item.strip():
                raise ConfigError(f"{where}: each keyterm must be a non-empty string")
            term = item.strip()
            if "," in term:
                raise ConfigError(f"{where}: keyterm {term!r} must not contain a comma")
            keyterms.append(term)
        languages.append(
            LanguageConfig(
                code=code,
                stt=str(_require(raw, "stt", where)),
                tts=str(_require(raw, "tts", where)),
                default=bool(raw.get("default", False)),
                voice=voice,
                keyterms=tuple(keyterms),
            )
        )
    default_language = next((lang.code for lang in languages if lang.default), languages[0].code)

    raw_limits = _mapping(data, "limits")
    limits = Limits(
        max_answer_tokens=int(raw_limits.get("max_answer_tokens", 150)),
        first_audio_target_s=float(raw_limits.get("first_audio_target_s", 3.0)),
        history_turns=int(raw_limits.get("history_turns", 4)),
    )
    if limits.max_answer_tokens <= 0:
        raise ConfigError(f"{path}: limits.max_answer_tokens must be positive")
    if limits.first_audio_target_s <= 0:
        raise ConfigError(f"{path}: limits.first_audio_target_s must be positive")
    if limits.history_turns < 0:
        raise ConfigError(f"{path}: limits.history_turns must be >= 0")

    raw_audio = _mapping(data, "audio")
    raw_audio_backend = raw_audio.get("backend")
    audio = AudioConfig(
        backend="null" if raw_audio_backend is None else str(raw_audio_backend),
        sample_rate=int(raw_audio.get("sample_rate", 16000)),
        tts_speed=float(raw_audio.get("tts_speed", 1.0)),
    )
    if audio.backend not in VALID_AUDIO_BACKENDS:
        raise ConfigError(
            f"{path}: audio.backend {audio.backend!r} not in {sorted(VALID_AUDIO_BACKENDS)}"
        )
    if audio.sample_rate <= 0:
        raise ConfigError(f"{path}: audio.sample_rate must be positive")
    if not 0.5 <= audio.tts_speed <= 2.0:
        raise ConfigError(f"{path}: audio.tts_speed must be between 0.5 and 2.0")

    raw_input = _mapping(data, "input")
    input_config = InputConfig(backend=str(raw_input.get("backend", "keyboard")))
    if input_config.backend not in VALID_INPUT_BACKENDS:
        raise ConfigError(f"{path}: input.backend {input_config.backend!r} is invalid")

    raw_stt = _mapping(data, "stt")
    stt_config = SttConfig(
        backend=str(raw_stt.get("backend", "moonshine")),
        model=str(raw_stt.get("model", "small")),
        compute_type=str(raw_stt.get("compute_type", "int8")),
        beam_size=int(raw_stt.get("beam_size", 1)),
    )
    if stt_config.backend not in VALID_STT_BACKENDS:
        raise ConfigError(f"{path}: stt.backend {stt_config.backend!r} is invalid")
    if stt_config.beam_size <= 0:
        raise ConfigError(f"{path}: stt.beam_size must be positive")

    raw_panel = _mapping(data, "panel")
    panel = PanelConfig(
        enabled=bool(raw_panel.get("enabled", True)),
        host=str(raw_panel.get("host", "127.0.0.1")),
        port=int(raw_panel.get("port", 8765)),
    )
    if not 1 <= panel.port <= 65535:
        raise ConfigError(f"{path}: panel.port must be between 1 and 65535")

    raw_gpio = _mapping(data, "gpio")
    gpio = GpioConfig(
        ptt=int(raw_gpio.get("ptt", 17)),
        model=int(raw_gpio.get("model", 27)),
        lang=int(raw_gpio.get("lang", 22)),
        lang_b=int(raw_gpio.get("lang_b", 24)),
        reset=int(raw_gpio.get("reset", 5)),
        led=int(raw_gpio.get("led", 18)),
    )
    for field_name in ("ptt", "model", "lang", "lang_b", "reset", "led"):
        if getattr(gpio, field_name) < 0:
            raise ConfigError(f"{path}: gpio.{field_name} must be >= 0")

    raw_llm = _as_dict(_require(data, "llm", str(path)), f"{path}: 'llm'")
    llm_backend = str(_require(raw_llm, "backend", f"{path}:llm"))
    if llm_backend not in VALID_LLM_BACKENDS:
        raise ConfigError(
            f"{path}: llm.backend {llm_backend!r} not in {sorted(VALID_LLM_BACKENDS)}"
        )
    default_model = str(_require(raw_llm, "default_model", f"{path}:llm"))
    llm_port = int(raw_llm.get("port", 9391))
    if not 1 <= llm_port <= 65535:
        raise ConfigError(f"{path}: llm.port must be between 1 and 65535")

    return AppConfig(
        languages=tuple(languages),
        default_language=default_language,
        limits=limits,
        audio=audio,
        input=input_config,
        stt_config=stt_config,
        panel=panel,
        gpio=gpio,
        llm_backend=llm_backend,
        default_model=default_model,
        llm_port=llm_port,
    )


def load_models(path: Path) -> ModelsConfig:
    path = Path(path)
    data = _read_yaml(path)
    raw_slots = _as_list(_require(data, "slots", str(path)), f"{path}: 'slots'")

    slots: list[ModelSlot] = []
    seen_ids: set[str] = set()
    for entry in raw_slots:
        raw = _as_dict(entry, f"{path}: each slot")
        slot_id = str(_require(raw, "id", str(path)))
        if slot_id in seen_ids:
            raise ConfigError(f"{path}: duplicate model slot {slot_id!r}")
        seen_ids.add(slot_id)

        runtime = str(_require(raw, "runtime", f"{path}:{slot_id}"))
        if runtime not in VALID_LLM_BACKENDS:
            raise ConfigError(f"{path}:{slot_id}: unknown runtime {runtime!r}")
        speed_class = str(_require(raw, "speed_class", f"{path}:{slot_id}"))
        if speed_class not in VALID_SPEED_CLASSES:
            raise ConfigError(f"{path}:{slot_id}: unknown speed_class {speed_class!r}")
        color = str(_require(raw, "color", f"{path}:{slot_id}"))
        if len(color) != 7 or not color.startswith("#"):
            raise ConfigError(f"{path}:{slot_id}: color must look like #rrggbb")
        size_gb = float(_require(raw, "size_gb", f"{path}:{slot_id}"))
        if size_gb <= 0:
            raise ConfigError(f"{path}:{slot_id}: size_gb must be positive")

        slots.append(
            ModelSlot(
                id=slot_id,
                runtime=runtime,
                model=str(_require(raw, "model", f"{path}:{slot_id}")),
                size_gb=size_gb,
                speed_class=speed_class,
                color=color,
                warm=bool(raw.get("warm", False)),
            )
        )
    return ModelsConfig(slots=tuple(slots))


def load_config(config_dir: Path) -> Config:
    config_dir = Path(config_dir)
    app = load_app(config_dir / "app.yaml")
    models = load_models(config_dir / "models.yaml")
    persona = load_persona(config_dir / "persona.yaml")
    try:
        models.get(app.default_model)
    except ConfigError as exc:
        raise ConfigError(
            f"llm.default_model {app.default_model!r} is not defined in models.yaml"
        ) from exc
    return Config(app=app, models=models, persona=persona, config_dir=config_dir)
