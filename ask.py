"""ask.py — поиск по чанкам с фильтром по правам, top-k и ответом LLM (этап 4, п. 4.7–4.9).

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

SYSTEM_PROMPT = """Ты — ассистент, который отвечает на вопросы ТОЛЬКО по предоставленному контексту.
Правила:
1. Используй только информацию из контекста. Не придумывай и не добавляй ничего от себя.
2. В конце ответа укажи источники в формате [source | location].
3. Если в контексте нет ответа на вопрос — ответь ровно: «нет данных».
4. Не упоминай, что ты «не нашёл» или «не знаю» — просто скажи «нет данных».
"""


def load_index() -> tuple[np.ndarray, list[dict]]:
    matrix = np.load(EMB_NPY)
    with EMB_JSONL.open(encoding="utf-8") as f:
        meta = [json.loads(line) for line in f if line.strip()]
    return matrix, meta


def embed_text(client: OpenAI, model: str, text: str) -> np.ndarray:
    response = client.embeddings.create(model=model, input=[text])
    return np.array(response.data[0].embedding, dtype=np.float32)


def cosine_scores(matrix: np.ndarray, query_vec: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vec)
    return (matrix @ query_vec) / np.where(norms == 0, 1, norms)


def search(user: str, query: str, top_k: int = 5) -> list[tuple[dict, float]]:
    matrix, meta = load_index()

    groups = set(user_groups(user))
    if not groups:
        print(f"Пользователь '{user}' не найден или не имеет групп.", file=sys.stderr)
        return []

    allowed_idx = [i for i, m in enumerate(meta) if groups & set(m["allowed_groups"])]
    if not allowed_idx:
        print("Нет доступных чанков для пользователя.", file=sys.stderr)
        return []

    base_url = os.getenv("LLM_BASE_URL")
    api_key = os.getenv("LLM_API_KEY")
    embed_model = os.getenv("EMBED_MODEL")
    client = OpenAI(base_url=base_url, api_key=api_key, timeout=60.0)

    q_vec = embed_text(client, embed_model, query)
    sub_matrix = matrix[allowed_idx]
    scores = cosine_scores(sub_matrix, q_vec)

    order = np.argsort(scores)[::-1][:top_k]
    return [(meta[allowed_idx[j]], float(scores[j])) for j in order]


def build_context(results: list[tuple[dict, float]]) -> str:
    """Формирует контекст для LLM из найденных фрагментов."""
    lines = []
    for i, (chunk, _score) in enumerate(results, 1):
        lines.append(
            f"[{i}] source={chunk['source']} | location={chunk['location']}\n"
            f"{chunk['text']}"
        )
    return "\n\n".join(lines)


def answer_with_llm(user: str, query: str, results: list[tuple[dict, float]]) -> str:
    base_url = os.getenv("LLM_BASE_URL")
    api_key = os.getenv("LLM_API_KEY")
    chat_model = os.getenv("CHAT_MODEL")
    client = OpenAI(base_url=base_url, api_key=api_key, timeout=60.0)

    context = build_context(results)
    user_message = (
        f"Вопрос: {query}\n\n"
        f"Контекст:\n{context}\n\n"
        f"Ответь только по контексту, со ссылками на источник в формате [source | location]."
    )

    response = client.chat.completions.create(
        model=chat_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
    )
    return response.choices[0].message.content


def main() -> int:
    parser = argparse.ArgumentParser(description="Поиск по чанкам с учётом прав и ответ LLM.")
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

    if not results:
        print("Ответ: нет данных")
        return 0

    answer = answer_with_llm(args.user, args.query, results)
    print("Ответ LLM:")
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())