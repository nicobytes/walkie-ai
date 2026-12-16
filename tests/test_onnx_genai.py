from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from walkie.llm.onnx_genai import OnnxGenAiBackend


class _FakeRuntime:
    def __init__(self) -> None:
        self.provider: str | None = None
        self.appended: list[str] = []
        self.model_path: str | None = None
        self.search_options: dict[str, Any] = {}
        self.generator: _FakeGenerator | None = None

    def Config(self, path: str) -> Any:  # noqa: N802
        self.model_path = path
        runtime = self

        class Config:
            def clear_providers(self) -> None:
                return None

            def append_provider(self, provider: str) -> None:
                runtime.provider = provider

        return Config()

    def Model(self, config: Any) -> Any:  # noqa: N802
        return object()

    def Tokenizer(self, model: Any) -> Any:  # noqa: N802
        class Tokenizer:
            def apply_chat_template(
                self, messages: list[dict[str, str]], add_generation_prompt: bool = True
            ) -> str:
                return f"<{messages[-1]['content']}>"

            def encode(self, text: str) -> list[int]:
                return [1, 2, 3, 4]

            def decode(self, tokens: list[int]) -> str:
                return f"t{tokens[0]}"

        return Tokenizer()

    def GeneratorParams(self, model: Any) -> Any:  # noqa: N802
        runtime = self

        class Params:
            def set_search_options(self, **kwargs: Any) -> None:
                runtime.search_options = kwargs

        return Params()

    def Generator(self, model: Any, params: Any) -> Any:  # noqa: N802
        generator = _FakeGenerator()
        self.generator = generator
        return generator


class _FakeGenerator:
    def __init__(self) -> None:
        self.steps = 0
        self.tokens: list[int] = []

    def append_tokens(self, tokens: list[int]) -> None:
        self.tokens = tokens

    def is_done(self) -> bool:
        return self.steps >= 2

    def generate_next_token(self) -> None:
        self.steps += 1

    def get_next_tokens(self) -> list[int]:
        return [self.steps]


def test_missing_model_dir_is_reported(tmp_path: Path) -> None:
    backend = OnnxGenAiBackend(model_path=tmp_path / "missing", runtime_module=_FakeRuntime())
    with pytest.raises(RuntimeError, match="missing ONNX GenAI model"):
        backend.load()


def test_chat_streams_tokens_through_generator(tmp_path: Path) -> None:
    runtime = _FakeRuntime()
    backend = OnnxGenAiBackend(
        model_path=tmp_path,
        provider="cpu",
        max_tokens=20,
        temperature=0.0,
        runtime_module=runtime,
    )
    backend.load()
    assert runtime.provider == "cpu"
    assert runtime.model_path == str(tmp_path)

    tokens: list[str] = []
    reply = backend.chat(
        [{"role": "system", "content": "sys"}, {"role": "user", "content": "hola"}],
        on_token=tokens.append,
    )
    assert reply == "t1t2"
    assert tokens == ["t1", "t2"]
    assert runtime.search_options["max_length"] == 4 + 20
    assert runtime.search_options["do_sample"] is False
    assert runtime.generator is not None
    assert runtime.generator.tokens == [1, 2, 3, 4]
    backend.reset()
    backend.close()
