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
    return load_yaml(ACCESS_FILE).get("folders", {})


def load_users() -> dict[str, list[str]]:
    return load_yaml(USERS_FILE).get("users", {})


def user_groups(user: str) -> list[str]:
    return load_users().get(user, [])




def normalize_source(source: str) -> str:
    """Приводит путь к виду 'hr/onboarding.docx' (без 'corpus/', с '/').

    corpus\\finance\\audit_report.pdf → finance/audit_report.pdf
    """
    s = source.replace("\\", "/")
    if s.startswith("corpus/"):
        s = s[len("corpus/"):]
    return s


def folder_allowed_groups_for_source(source: str) -> list[str]:
    """Группы для файла по пути source (относительно corpus/)."""
    access = load_access()
    parts = Path(normalize_source(source)).parts
    for i in range(len(parts), 0, -1):
        candidate = "/".join(parts[:i])
        if candidate in access:
            return access[candidate]
    return []


def allowed_folders(user: str) -> set[str]:
    """Папки (ключи access.yaml), доступные пользователю по его группам."""
    groups = set(user_groups(user))
    return {
        folder
        for folder, folder_groups in load_access().items()
        if groups & set(folder_groups)
    }