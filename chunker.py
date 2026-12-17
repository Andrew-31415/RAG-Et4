"""chunker.py — разбиение фрагментов корпуса на чанки по предложениям (этап 4, п. 4).

Вход:  corpus.json  — список {source, location, text} (результат main.py)
Выход: chunks.jsonl — по одному чанку на строку:
       {id, source, location, text, allowed_groups}

Чанкинг — по предложениям; бессмысленные короткие обрывки (только цифры/пунктуация)
отфильтровываются.
"""

import json
import re
from pathlib import Path

from access import folder_allowed_groups_for_source

BASE = Path(__file__).resolve().parent
CORPUS_JSON = BASE / "corpus.json"
CHUNKS_JSONL = BASE / "chunks.jsonl"

MAX_CHARS = 800          # максимальный размер чанка (символов)
OVERLAP_CHARS = 100      # перекрытие между соседними чанками (символов)
MIN_WORDS = 2            # минимум «осмысленных» слов в чанке

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+|\n+")
_WORD_RE = re.compile(r"[A-Za-zА-Яа-яЁё]{3,}")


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
    """Чанк осмысленный: минимум MIN_WORDS слов из букв длиной >= 3."""
    return len(_WORD_RE.findall(text)) >= MIN_WORDS


def chunk_fragment(fragment: dict, max_chars: int, overlap: int) -> list[str]:
    text = fragment["text"].strip()
    if not text:
        return []
    return _split_by_sentences(text, max_chars, overlap)


def main() -> None:
    data = json.loads(CORPUS_JSON.read_text(encoding="utf-8"))

    chunks: list[dict] = []
    skipped_chunks: list[dict] = []   # ← накапливаем отсеянные

    for fragment in data:
        allowed_groups = folder_allowed_groups_for_source(fragment["source"])
        pieces = chunk_fragment(fragment, MAX_CHARS, OVERLAP_CHARS)
        for piece in pieces:
            if not is_meaningful(piece):
                skipped_chunks.append({
                    "source": fragment["source"],
                    "location": fragment["location"],
                    "text": piece,
                })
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

    print(f"Фрагментов: {len(data)} → чанков: {len(chunks)} (отсеяно: {len(skipped_chunks)})")
    print(f"Сохранено: {CHUNKS_JSONL.name}")

    # последние 50 отсеянных
    if skipped_chunks:
        print(f"\nПоследние {min(50, len(skipped_chunks))} отсеянных чанков:")
        for item in skipped_chunks[-50:]:
            print(f"  [{item['source']} | {item['location']}] {item['text']!r}")


if __name__ == "__main__":
    main()