"""ask.py — поиск по чанкам с фильтром по правам и top-k (этап 4, п. 4.7–4.8).

Использование:
    uv run python ask.py --user ivan "Сколько дней отпуска?"
"""

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI

from access import user_groups

load_dotenv(Path(__file__).resolve().parent / ".env")

BASE = Path(__file__).resolve().parent
EMB_NPY = BASE / "embeddings.npy"
EMB_JSONL = BASE / "embeddings.jsonl"


def load_index() -> tuple[np.ndarray, list[dict]]:
    matrix = np.load(EMB_NPY)
    with EMB_JSONL.open(encoding="utf-8") as f:
        meta = [json.loads(line) for line in f if line.strip()]
    return matrix, meta


def embed_query(client: OpenAI, model: str, query: str) -> np.ndarray:
    response = client.embeddings.create(model=model, input=[query])
    return np.array(response.data[0].embedding, dtype=np.float32)


def cosine_scores(matrix: np.ndarray, query_vec: np.ndarray) -> np.ndarray:
    # косинусное сходство: dot / (norm * norm)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vec)
    return (matrix @ query_vec) / np.where(norms == 0, 1, norms)


def search(user: str, query: str, top_k: int = 5) -> list[tuple[dict, float]]:
    matrix, meta = load_index()

    groups = set(user_groups(user))
    if not groups:
        print(f"Пользователь '{user}' не найден или не имеет групп.", file=sys.stderr)
        return []

    # 1) ФИЛЬТР ПО ПРАВАМ — до поиска
    allowed_idx = [
        i for i, m in enumerate(meta)
        if groups & set(m["allowed_groups"])
    ]
    if not allowed_idx:
        print("Нет доступных чанков для пользователя.", file=sys.stderr)
        return []

    # 2) Эмбеддинг вопроса
    base_url = os.getenv("LLM_BASE_URL")
    api_key = os.getenv("LLM_API_KEY")
    embed_model = os.getenv("EMBED_MODEL")
    client = OpenAI(base_url=base_url, api_key=api_key, timeout=60.0)
    q_vec = embed_query(client, embed_model, query)

    # 3) Косинусное сходство только по доступным чанкам
    sub_matrix = matrix[allowed_idx]
    scores = cosine_scores(sub_matrix, q_vec)

    # 4) top-k
    order = np.argsort(scores)[::-1][:top_k]
    return [(meta[allowed_idx[j]], float(scores[j])) for j in order]


def main() -> int:
    parser = argparse.ArgumentParser(description="Поиск по чанкам с учётом прав.")
    parser.add_argument("--user", required=True, help="Пользователь (из users.yaml)")
    parser.add_argument("--top-k", type=int, default=5, help="Сколько фрагментов вернуть")
    parser.add_argument("query", help="Вопрос")
    args = parser.parse_args()

    results = search(args.user, args.query, args.top_k)

    print(f"\nПользователь: {args.user}")
    print(f"Вопрос: {args.query}")
    print(f"Найдено (top-{args.top_k}):\n")

    for i, (chunk, score) in enumerate(results, 1):
        print(f"{i}. score={score:.4f}  [{chunk['source']} | {chunk['location']}]")
        print(f"   {chunk['text'][:200]}")
        print()

    return 0


if __name__ == "__main__":
    sys.exit(main())