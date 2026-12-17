"""embeddings.py — эмбеддинги для чанков (этап 4, п. 4.6).

Вход:  chunks.jsonl  — {id, source, location, text, allowed_groups}
Выход: embeddings.npy   — матрица (N, dim), float32
       embeddings.jsonl — метаданные по строке на чанк
       embeddings_meta.json — {text_hash: vector_index} для инкрементальности

Батчи + повторы при 429/5xx/сетевых ошибках. Хэш текста — чтобы не пересчитывать
эмбеддинги для неизменённых чанков.
"""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)

load_dotenv(Path(__file__).resolve().parent / ".env")

BASE = Path(__file__).resolve().parent
CHUNKS_FILE = BASE / "chunks.jsonl"
EMB_NPY = BASE / "embeddings.npy"
EMB_JSONL = BASE / "embeddings.jsonl"
EMB_META = BASE / "embeddings_meta.json"

BATCH_SIZE = 32
MAX_RETRIES = 3
RETRY_DELAY = 2.0


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_chunks() -> list[dict]:
    with CHUNKS_FILE.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_meta() -> dict:
    if EMB_META.exists():
        return json.loads(EMB_META.read_text(encoding="utf-8"))
    return {}


def embed_batch(client: OpenAI, model: str, texts: list[str]) -> list[list[float]]:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.embeddings.create(model=model, input=texts)
            return [item.embedding for item in response.data]
        except (RateLimitError, InternalServerError, APITimeoutError, APIConnectionError) as exc:
            if attempt < MAX_RETRIES:
                print(f"    Батч: {type(exc).__name__}, повтор через {RETRY_DELAY}s...", file=sys.stderr)
                time.sleep(RETRY_DELAY)
                continue
            raise
        except APIError as exc:
            print(f"    Ошибка API: {exc}", file=sys.stderr)
            raise
    raise RuntimeError("Не удалось получить эмбеддинги")


def main() -> int:
    base_url = os.getenv("LLM_BASE_URL")
    api_key = os.getenv("LLM_API_KEY")
    embed_model = os.getenv("EMBED_MODEL")
    if not all([base_url, api_key, embed_model]):
        print("Не заданы LLM_BASE_URL / LLM_API_KEY / EMBED_MODEL", file=sys.stderr)
        return 1

    chunks = load_chunks()
    print(f"Чанков: {len(chunks)}")

    old_vectors = np.load(EMB_NPY) if EMB_NPY.exists() else np.zeros((0, 0), dtype=np.float32)
    old_meta = load_meta()
    old_hash_to_idx = {h: i for h, i in old_meta.items()}
    old_dim = old_vectors.shape[1] if old_vectors.size else None

    hashes = [text_hash(c["text"]) for c in chunks]
    to_compute: list[int] = [i for i, h in enumerate(hashes) if h not in old_hash_to_idx]

    total_batches = (len(to_compute) + BATCH_SIZE - 1) // BATCH_SIZE if to_compute else 0

    print(f"Уже есть: {len(chunks) - len(to_compute)}, нужно посчитать: {len(to_compute)}")
    print(f"Батчей: {total_batches} (размер батча: {BATCH_SIZE})")

    client = OpenAI(base_url=base_url, api_key=api_key, timeout=60.0)

    new_vectors: list[list[float]] = []
    start_time = time.time()

    for b, start in enumerate(range(0, len(to_compute), BATCH_SIZE), 1):
        batch_idx = to_compute[start:start + BATCH_SIZE]
        batch_texts = [chunks[i]["text"] for i in batch_idx]

        # прогресс до запроса
        print(f"  [батч {b}/{total_batches}] {len(batch_texts)} текстов...", end="", flush=True)

        vectors = embed_batch(client, embed_model, batch_texts)
        new_vectors.extend(vectors)

        done = min(start + BATCH_SIZE, len(to_compute))
        elapsed = time.time() - start_time
        rate = done / elapsed if elapsed > 0 else 0

        # прогресс после запроса (одной строкой)
        print(f" готово ({done}/{len(to_compute)}, {rate:.1f} чанков/с)")

    if to_compute:
        elapsed = time.time() - start_time
        print(f"\nПосчитано {len(to_compute)} чанков за {elapsed:.1f} с "
              f"({len(to_compute)/elapsed:.1f} чанков/с)")

    dim = old_dim or (len(new_vectors[0]) if new_vectors else 0)
    if dim == 0:
        print("Нет эмбеддингов и нечего считать — выходим", file=sys.stderr)
        return 1

    matrix = np.zeros((len(chunks), dim), dtype=np.float32)
    for i, h in enumerate(hashes):
        if h in old_hash_to_idx:
            matrix[i] = old_vectors[old_hash_to_idx[h]]

    for j, idx in enumerate(to_compute):
        matrix[idx] = new_vectors[j]

    np.save(EMB_NPY, matrix)

    with EMB_JSONL.open("w", encoding="utf-8") as f:
        for i, c in enumerate(chunks):
            f.write(json.dumps({
                "id": c["id"],
                "source": c["source"],
                "location": c["location"],
                "allowed_groups": c["allowed_groups"],
                "text_hash": hashes[i],
                "text": c["text"],
            }, ensure_ascii=False) + "\n")

    EMB_META.write_text(
        json.dumps({h: i for i, h in enumerate(hashes)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"Сохранено: {EMB_NPY.name} ({matrix.shape}), {EMB_JSONL.name}, {EMB_META.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())