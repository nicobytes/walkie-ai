"""Phi-4-mini ONNX Runtime GenAI backend.

Loads a local ONNX model directory (``genai_config.json`` + weights) through
``onnxruntime_genai`` lazily, so pytest/mock mode never require the package.
The model directory can be passed explicitly (``model_path``) or lives under
``~/.walkie-ai/models/<model>`` / ``WALKIE_ONNX_MODEL_DIR``.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


def _resolve_model_dir(model: str, model_path: Path | None) -> Path:
    if model_path is not None:
        return model_path
    env_dir = os.environ.get("WALKIE_ONNX_MODEL_DIR")
    if env_dir:
        return Path(env_dir).expanduser()
    candidate = Path(model).expanduser()
    if candidate.exists():
        return candidate
    return Path.home() / ".walkie-ai" / "models" / model


class OnnxGenAiBackend:
    name = "onnx_genai"

    def __init__(
        self,
        model: str = "phi4-mini-int4",
        *,
        model_path: Path | None = None,
        provider: str = "cpu",
        max_tokens: int = 150,
        temperature: float = 0.7,
        runtime_module: Any = None,
    ) -> None:
        self.model = model
        self.model_path = _resolve_model_dir(model, model_path)
        self.provider = provider
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._runtime_module = runtime_module
        self._rt: Any = None
        self._engine_model: Any = None
        self._tokenizer: Any = None
        self._loaded = False

    def _get_runtime(self) -> Any:
        if self._runtime_module is not None:
            return self._runtime_module
        import onnxruntime_genai as og  # type: ignore[reportMissingImports]

        return og

    def load(self) -> None:
        if self._loaded:
            return
        if not self.model_path.is_dir():
            raise RuntimeError(
                f"missing ONNX GenAI model directory: {self.model_path} (slot model {self.model!r})"
            )
        log.info("loading ONNX GenAI model from %s (%s)", self.model_path, self.provider)
        runtime = self._get_runtime()
        config = runtime.Config(str(self.model_path))
        config.clear_providers()
        config.append_provider(self.provider)
        self._rt = runtime
        self._engine_model = runtime.Model(config)
        self._tokenizer = runtime.Tokenizer(self._engine_model)
        self._loaded = True

    def reset(self) -> None:
        return None

    def _prompt(self, messages: Sequence[dict[str, str]]) -> str:
        chat_messages = [
            {"role": message.get("role", "user"), "content": message.get("content", "")}
            for message in messages
        ]
        try:
            rendered: Any = self._tokenizer.apply_chat_template(
                chat_messages, add_generation_prompt=True
            )
            if isinstance(rendered, str):
                return rendered
        except Exception:
            pass
        return "\n".join(f"{message['role']}: {message['content']}" for message in chat_messages)

    def chat(
        self,
        messages: Sequence[dict[str, str]],
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        if not self._loaded:
            self.load()
        prompt = self._prompt(messages)
        token_ids: Any = self._tokenizer.encode(prompt)
        params: Any = self._rt.GeneratorParams(self._engine_model)
        prompt_length = len(token_ids)
        params.set_search_options(
            max_length=prompt_length + self.max_tokens,
            temperature=self.temperature,
            do_sample=self.temperature > 0,
        )
        generator: Any = self._rt.Generator(self._engine_model, params)
        generator.append_tokens(token_ids)
        parts: list[str] = []
        while not generator.is_done():
            generator.generate_next_token()
            text: Any = self._tokenizer.decode(generator.get_next_tokens())
            if not isinstance(text, str) or not text:
                continue
            parts.append(text)
            if on_token is not None:
                on_token(text)
        return "".join(parts)

    def close(self) -> None:
        self._tokenizer = None
        self._engine_model = None
        self._rt = None
        self._loaded = False
