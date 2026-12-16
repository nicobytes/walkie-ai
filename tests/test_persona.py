from pathlib import Path

import pytest

from walkie.persona import Persona, PersonaError, greeting_for, load_persona, persona_hash

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def test_load_real_persona():
    persona = load_persona(CONFIG_DIR / "persona.yaml")
    assert persona.id == "walkie-companion"
    assert persona.name == "Walkie"
    assert "walkie-talkie" in persona.prompt
    assert 0.0 <= persona.temperature <= 2.0
    assert persona.max_tokens > 0
    assert greeting_for(persona, "es") == "Listo."


def test_hash_is_stable_and_content_sensitive():
    base = Persona(id="p", name="P", prompt="Hello", greeting={"en": "Hi"})
    same = Persona(id="p", name="P", prompt="Hello", greeting={"en": "Hi"})
    different = Persona(id="p", name="P", prompt="Hello!", greeting={"en": "Hi"})
    assert persona_hash(base) == persona_hash(same)
    assert persona_hash(base) != persona_hash(different)
    assert len(persona_hash(base)) == 64


def test_greeting_falls_back_to_english_and_empty():
    persona = Persona(id="p", name="P", prompt="x", greeting={"en": "Ready"})
    assert greeting_for(persona, "es") == "Ready"
    assert greeting_for(Persona(id="p", name="P", prompt="x"), "es") == ""


def test_rejects_missing_prompt(tmp_path: Path) -> None:
    path = tmp_path / "persona.yaml"
    path.write_text("id: x\nname: X\n", encoding="utf-8")
    with pytest.raises(PersonaError, match="prompt"):
        load_persona(path)


@pytest.mark.parametrize("temperature", [2.5, -0.1, "hot"])
def test_rejects_bad_temperature(tmp_path: Path, temperature: float | str) -> None:
    path = tmp_path / "persona.yaml"
    path.write_text(
        f"id: x\nname: X\nprompt: hi\ntemperature: {temperature}\n",
        encoding="utf-8",
    )
    with pytest.raises(PersonaError, match="temperature"):
        load_persona(path)


def test_rejects_non_positive_max_tokens(tmp_path: Path) -> None:
    path = tmp_path / "persona.yaml"
    path.write_text("id: x\nname: X\nprompt: hi\nmax_tokens: 0\n", encoding="utf-8")
    with pytest.raises(PersonaError, match="max_tokens"):
        load_persona(path)
