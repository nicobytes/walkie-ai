from walkie.audio.chunker import (
    StreamingChunker,
    chunk_text,
    pop_complete_sentences,
    split_sentences,
)


def test_split_sentences_spanish_and_english_punctuation() -> None:
    text = "¿Cómo estás? ¡Qué buen día! Ready when you are. Let's go!"
    assert split_sentences(text) == [
        "¿Cómo estás?",
        "¡Qué buen día!",
        "Ready when you are.",
        "Let's go!",
    ]


def test_split_sentences_preserves_decimals_and_abbreviations() -> None:
    text = "La versión 3.14 pesa 2.5 kg. El Dr. García llega a las 10.30 a.m. hoy, p.ej. temprano."
    assert split_sentences(text) == [
        "La versión 3.14 pesa 2.5 kg.",
        "El Dr. García llega a las 10.30 a.m. hoy, p.ej. temprano.",
    ]


def test_chunk_text_respects_max_chars_and_packs_short_sentences() -> None:
    text = "Hola. ¿Todo bien? Este mensaje explica un poco más cómo funciona el radio portátil."
    chunks = chunk_text(text, max_chars=40)
    assert len(chunks) >= 2
    assert all(len(chunk) <= 40 for chunk in chunks)
    assert chunks[0] == "Hola. ¿Todo bien?"


def test_chunk_text_splits_long_clause_by_words() -> None:
    text = "uno dos tres cuatro cinco seis siete ocho nueve diez once doce"
    chunks = chunk_text(text, max_chars=20)
    assert len(chunks) >= 3
    assert all(len(chunk) <= 20 for chunk in chunks)
    assert " ".join(chunks) == text


def test_pop_complete_sentences_waits_for_whitespace_and_guards_decimals() -> None:
    assert pop_complete_sentences("Hola. ") == (["Hola."], "")
    assert pop_complete_sentences("Hola.") == ([], "Hola.")
    assert pop_complete_sentences("La v 3.14 es") == ([], "La v 3.14 es")
    complete, tail = pop_complete_sentences("Dr. García llegó. Hola")
    assert complete == ["Dr. García llegó."]
    assert tail == "Hola"


def test_streaming_chunker_emits_complete_sentences_then_flushes_tail() -> None:
    chunker = StreamingChunker(max_chars=40)
    assert chunker.feed("Hola. ") == ["Hola."]
    assert chunker.feed("¿Todo ") == []
    assert chunker.feed("bien? ") == ["¿Todo bien?"]
    assert chunker.feed("Sin puntuación") == []
    assert chunker.flush() == ["Sin puntuación"]
    assert chunker.flush() == []
