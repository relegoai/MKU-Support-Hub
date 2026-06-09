# pipeline/chunker.py
from __future__ import annotations

import csv
import json
from pathlib import Path

import tiktoken

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None


def normalize_text(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


def _json_to_text(value) -> str:
    if isinstance(value, dict):
        return "\n".join(f"{key}: {_json_to_text(item)}" for key, item in value.items())
    if isinstance(value, list):
        return "\n".join(_json_to_text(item) for item in value)
    return str(value)


def extract_text_from_file(filepath: str) -> str:
    path = Path(filepath)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        if PdfReader is None:
            raise RuntimeError("pypdf is not installed. Please add 'pypdf' to requirements and install.")

        reader = PdfReader(str(path))
        pages: list[str] = []
        for page in reader.pages:
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            if text.strip():
                pages.append(text.strip())
        return "\n\n".join(pages).strip()

    if suffix in {".md", ".txt"}:
        return path.read_text(encoding="utf-8")

    if suffix == ".json":
        return _json_to_text(json.loads(path.read_text(encoding="utf-8")))

    if suffix == ".csv":
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = []
            for row in reader:
                rows.append(" | ".join(f"{key}: {value}" for key, value in row.items()))
        return "\n".join(rows)

    return path.read_text(encoding="utf-8")


def get_chunks(text: str, chunk_size=500, overlap=50):
    """Splits text into token-sized chunks with overlap."""
    cleaned_text = normalize_text(text)
    if not cleaned_text:
        return []

    enc = tiktoken.get_encoding("cl100k_base")
    tokens = enc.encode(cleaned_text)

    chunks = []
    i = 0
    step = max(1, chunk_size - overlap)
    while i < len(tokens):
        chunk_tokens = tokens[i : i + chunk_size]
        chunk_text = enc.decode(chunk_tokens).strip()
        if chunk_text:
            chunks.append(chunk_text)
        i += step
    return chunks


def process_file(filepath: str, chunk_size=500, overlap=50) -> list[str]:
    text = extract_text_from_file(filepath)
    return get_chunks(text, chunk_size, overlap)