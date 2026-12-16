from pathlib import Path

from scripts.build_persona import build_persona
from walkie.persona import load_persona, persona_hash

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def test_build_persona_writes_artifact_with_matching_hash(tmp_path: Path) -> None:
    out = tmp_path / "build" / "persona.json"
    artifact = build_persona(CONFIG_DIR, out)

    expected = persona_hash(load_persona(CONFIG_DIR / "persona.yaml"))
    assert artifact["hash"] == expected
    assert artifact["persona"]["id"] == "walkie-companion"
    assert out.is_file()
    assert expected in out.read_text(encoding="utf-8")
