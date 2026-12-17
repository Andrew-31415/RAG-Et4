"""chunker.py — разбиение фрагментов корпуса на чанки по предложениям (этап 4, п. 4).

Вход:  corpus.json  — список {source, location, text} (результат main.py)
Выход: chunks.jsonl — по одному чанку на строку:
       {id, source, location, text, allowed_groups}

URL и bibliography-вставки (Accessed ... at http) вычищаются из текста,
а не выбрасывают чанк целиком.
"""

import json
import re
from pathlib import Path

from access import folder_allowed_groups_for_source

BASE = Path(__file__).resolve().parent
CORPUS_JSON = BASE / "corpus.json"
CHUNKS_JSONL = BASE / "chunks.jsonl"

MAX_CHARS = 800
OVERLAP_CHARS = 100
MIN_WORDS = 2

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+|\n+")
_WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁё]{3,}")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_BIBLIO_RE = re.compile(r"\(?\s*Accessed\s+\w+\s+\d+,\s+\d{4},\s+at\s+https?://\S+\s*\)?", re.IGNORECASE)
_IN_RUSSIAN_RE = re.compile(r"\[In Russian\.?\]\s*", re.IGNORECASE)


def clean_text(text: str) -> str:
    """Убирает URL, bibliography-вставки и [In Russian.]."""
    text = _BIBLIO_RE.sub("", text)
    text = _URL_RE.sub("", text)
    text = _IN_RUSSIAN_RE.sub("", text)
    return " ".join(text.split()).strip()


def _sentences(text: str) -> list[str]:
    parts = _SENTENCE_SPLIT.split(text.strip())
    return [p.strip() for p in parts if p.strip()]


def _tail_overlap(sentences: list[str], overlap_chars: int) -> list[str]:
    tail: list[str] = []
    total = 0
    for s in reversed(sentences):
        tail.insert(0, s)
        total += len(s) + 1
        if total >= overlap_chars:
            break
    return tail


def _split_by_sentences(text: str, max_chars: int, overlap: int) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    sents = _sentences(text)
    if not sents:
        return [text]

    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0

    for sent in sents:
        if len(sent) > max_chars:
            if buf:
                chunks.append(" ".join(buf))
                buf, buf_len = [], 0
            words = sent.split(" ")
            cur = ""
            for w in words:
                if cur and len(cur) + 1 + len(w) > max_chars:
                    chunks.append(cur)
                    cur = w
                else:
                    cur = f"{cur} {w}".strip() if cur else w
            if cur:
                chunks.append(cur)
            continue

        if buf and buf_len + len(sent) + 1 > max_chars:
            chunks.append(" ".join(buf))
            buf = _tail_overlap(buf, overlap)
            buf_len = sum(len(s) + 1 for s in buf)

        buf.append(sent)
        buf_len += len(sent) + 1

    if buf:
        chunks.append(" ".join(buf))

    return chunks


def is_meaningful(text: str) -> bool:
    return len(_WORD_RE.findall(text)) >= MIN_WORDS


def chunk_fragment(fragment: dict, max_chars: int, overlap: int) -> list[str]:
    text = clean_text(fragment["text"])   # ← чистим URL/bibliography
    if not text:
        return []
    return _split_by_sentences(text, max_chars, overlap)


def main() -> None:
    data = json.loads(CORPUS_JSON.read_text(encoding="utf-8"))

    chunks: list[dict] = []
    skipped = 0

    for fragment in data:
        allowed_groups = folder_allowed_groups_for_source(fragment["source"])
        pieces = chunk_fragment(fragment, MAX_CHARS, OVERLAP_CHARS)
        for piece in pieces:
            if not is_meaningful(piece):
                skipped += 1
                continue
            chunks.append({
                "id": f"chunk-{len(chunks):05d}",
                "source": fragment["source"],
                "location": fragment["location"],
                "text": piece,
                "allowed_groups": allowed_groups,
            })

    with CHUNKS_JSONL.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"Фрагментов: {len(data)} → чанков: {len(chunks)} (отсеяно: {skipped})")
    print(f"Сохранено: {CHUNKS_JSONL.name}")


if __name__ == "__main__":
    main()