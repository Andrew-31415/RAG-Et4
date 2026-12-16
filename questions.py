"""questions.py — загрузка тестовых вопросов (этап 4, п. 3)."""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
QUESTIONS_FILE = BASE / "questions.jsonl"


def load_questions(path: Path = QUESTIONS_FILE) -> list[dict]:
    items = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items

#Проверка
if __name__ == "__main__":
    qs = load_questions()
    print(f"Всего вопросов: {len(qs)}")
    by_user = {}
    for q in qs:
        by_user.setdefault(q["user"], []).append(q)
    for user, items in by_user.items():
        print(f"  {user}: {len(items)}")