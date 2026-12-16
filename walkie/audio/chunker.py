"""Sentence splitting and chunking for low-latency TTS synthesis."""

from __future__ import annotations

import re

_ABBREVIATIONS = frozenset(
    {
        "dr",
        "dra",
        "sr",
        "sra",
        "srta",
        "prof",
        "mr",
        "mrs",
        "ms",
        "st",
        "vs",
        "etc",
        "fig",
        "approx",
        "a.m",
        "p.m",
        "p.ej",
        "e.g",
        "i.e",
        "u.s",
        "a.i",
    }
)

_CANDIDATE_BREAK = re.compile(r"([.!?]+[\"'”»)]*)(?=\s+|$)")
_CLAUSE_BREAK = re.compile(r"([,;:]\s+|\s+—\s+)")


def _ends_with_abbreviation(prefix: str) -> bool:
    token = prefix.rstrip().rsplit(None, 1)[-1] if prefix.strip() else ""
    cleaned = token.lstrip("¿¡(\"'“«").rstrip(".!?:,;\"'”»)")
    if not cleaned:
        return False
    return cleaned.lower() in _ABBREVIATIONS


def _is_decimal_boundary(text: str, dot_index: int) -> bool:
    return (
        0 < dot_index < len(text) - 1
        and text[dot_index] == "."
        and text[dot_index - 1].isdigit()
        and text[dot_index + 1].isdigit()
    )


def split_sentences(text: str) -> list[str]:
    """Split text into spoken sentences while guarding decimals and abbreviations."""
    normalized = " ".join(text.strip().split())
    if not normalized:
        return []

    sentences: list[str] = []
    start = 0
    for match in _CANDIDATE_BREAK.finditer(normalized):
        punct = match.group(1)
        punct_start = match.start(1)
        end = match.end(1)
        if punct.startswith("."):
            if _is_decimal_boundary(normalized, punct_start):
                continue
            if end < len(normalized) and not normalized[end].isspace():
                continue
            if _ends_with_abbreviation(normalized[start:end]):
                continue
        piece = normalized[start:end].strip()
        if piece:
            sentences.append(piece)
        start = end

    tail = normalized[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def _split_long_sentence(sentence: str, max_chars: int) -> list[str]:
    if len(sentence) <= max_chars:
        return [sentence]

    parts = _CLAUSE_BREAK.split(sentence)
    clauses: list[str] = []
    idx = 0
    while idx < len(parts):
        chunk = parts[idx]
        if idx + 1 < len(parts):
            chunk += parts[idx + 1]
        stripped = chunk.strip()
        if stripped:
            clauses.append(stripped)
        idx += 2

    chunks: list[str] = []
    current = ""
    for clause in clauses:
        if len(clause) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_by_words(clause, max_chars))
            continue
        candidate = clause if not current else f"{current} {clause}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            current = clause
    if current:
        chunks.append(current)
    return chunks


def _split_by_words(text: str, max_chars: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for word in text.split():
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current = f"{current} {word}"
        else:
            chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def chunk_text(text: str, max_chars: int = 140) -> list[str]:
    """Pack sentences into TTS chunks bounded by ``max_chars``."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    sentences = split_sentences(text)
    if not sentences:
        return []

    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        for piece in _split_long_sentence(sentence, max_chars):
            candidate = piece if not current else f"{current} {piece}"
            if len(candidate) <= max_chars:
                current = candidate
            else:
                chunks.append(current)
                current = piece
    if current:
        chunks.append(current)
    return chunks
