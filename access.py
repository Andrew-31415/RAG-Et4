"""access.py — чтение прав доступа: access.yaml и users.yaml (этап 4, п. 2)."""

from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent
ACCESS_FILE = BASE / "access.yaml"
USERS_FILE = BASE / "users.yaml"


def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_access() -> dict[str, list[str]]:
    """Возвращает {папка: [группы]}."""
    data = load_yaml(ACCESS_FILE)
    return data.get("folders", {})


def load_users() -> dict[str, list[str]]:
    """Возвращает {пользователь: [группы]}."""
    data = load_yaml(USERS_FILE)
    return data.get("users", {})


def user_groups(user: str) -> list[str]:
    """Группы пользователя. Неизвестный пользователь → пустой список."""
    return load_users().get(user, [])


def allowed_folders(user: str) -> set[str]:
    """Папки, доступные пользователю (по его группам)."""
    groups = set(user_groups(user))
    folders = load_access()
    return {
        folder
        for folder, folder_groups in folders.items()
        if groups & set(folder_groups)
    }


def folder_allowed_groups(folder: str) -> list[str]:
    """Группы, которым доступна папка (для payload чанка)."""
    return load_access().get(folder, [])

#if __name__ == "__main__":
#    for user in ("ivan", "maria", "petr", "unknown"):
#        print(f"{user}: группы={user_groups(user)}, папки={sorted(allowed_folders(user))}")