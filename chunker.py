"""chunker.py — разбиение фрагментов корпуса на чанки (этап 4, п. 4).

Вход:  corpus.json  — список {source, location, text} (результат main.py)
Выход: chunks.jsonl — по одному чанку на строку:
       {id, source, location, text, allowed_groups}
"""

import json
import re
from pathlib import Path

from access import folder_allowed_groups_for_source

BASE = Path(__file__).resolve().parent
CORPUS_JSON = BASE / "corpus.json"
CHUNKS_JSONL = BASE / "chunks.jsonl"

# параметры чанкинга (для экспериментов 4.10 можно менять)
MAX_CHARS = 800          # максимальный размер чанка (символов)
OVERLAP_CHARS = 100      # перекрытие между соседними чанками


def _split_long_text(text: str, max_chars: int, overlap: int) -> list[str]:
    """Режет длинный текст на куски по max_chars с перекрытием overlap.

    Старается резать по границе предложения/строки, а не посреди слова.
    """
    text = text.strip()
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        # пытаемся сдвинуть конец к последнему пробелу/переносу в пределах окна
        if end < len(text):
            cut = max(text.rfind(" ", start, end), text.rfind("\n", start, end))
            if cut > start + max_chars // 2:
                end = cut
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)   # шаг с перекрытием
    return chunks


def _chunk_by_paragraphs(text: str, max_chars: int, overlap: int) -> list[str]:
    """Для DOCX: режет по абзацам (строки), склеивая короткие в чанк до max_chars."""
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    if not paragraphs:
        return []
    if all(len(p) <= max_chars for p in paragraphs) and sum(len(p) for p in paragraphs) <= max_chars:
        return ["\n".join(paragraphs)]

    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0
    for p in paragraphs:
        if len(p) > max_chars:
            # очень длинный абзац — режем отдельно
            if buf:
                chunks.append("\n".join(buf))
                buf, buf_len = [], 0
            chunks.extend(_split_long_text(p, max_chars, overlap))
            continue
        if buf_len + len(p) + 1 > max_chars and buf:
            chunks.append("\n".join(buf))
            buf, buf_len = [], 0
        buf.append(p)
        buf_len += len(p) + 1
    if buf:
        chunks.append("\n".join(buf))
    return chunks


def chunk_fragment(fragment: dict, max_chars: int, overlap: int) -> list[str]:
    """Разбивает один фрагмент {source, location, text} на тексты чанков."""
    source = fragment["source"]
    text = fragment["text"].strip()
    if not text:
        return []

    suffix = Path(source).suffix.lower()

    if suffix == ".docx":
        # DOCX: по абзацам (внутри уже разбит по заголовкам в loaders.py)
        return _chunk_by_paragraphs(text, max_chars, overlap)
    if suffix == ".pptx":
        # PPTX: слайд = чанк; если слайд длинный — режем
        return _split_long_text(text, max_chars, overlap)
    if suffix == ".pdf":
        # PDF: страница = фрагмент; если страница длинная — режем
        return _split_long_text(text, max_chars, overlap)
    # прочие — как текст
    return _split_long_text(text, max_chars, overlap)


def main() -> None:
    data = json.loads(CORPUS_JSON.read_text(encoding="utf-8"))

    chunks: list[dict] = []
    for fragment in data:
        allowed_groups = folder_allowed_groups_for_source(fragment["source"])
        pieces = chunk_fragment(fragment, MAX_CHARS, OVERLAP_CHARS)
        for piece in pieces:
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

    print(f"Фрагментов: {len(data)} → чанков: {len(chunks)}")
    print(f"Сохранено: {CHUNKS_JSONL.name}")


if __name__ == "__main__":
    main()