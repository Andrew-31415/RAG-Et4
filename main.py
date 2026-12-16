"""main.py — CLI: обход папки и извлечение текста из PDF/PPTX/DOCX в JSON (A7)."""

import argparse
import json
import sys
from pathlib import Path


from loaders import load_docx, load_pdf, load_pptx

LOADERS = {
    ".pdf": load_pdf,
    ".pptx": load_pptx,
    ".docx": load_docx,
}


def extract_all(src: Path) -> list[dict]:
    """Обходит src и собирает фрагменты из всех поддерживаемых файлов."""
    result: list[dict] = []

    for path in sorted(src.rglob("*")):
        if not path.is_file():
            continue

        loader = LOADERS.get(path.suffix.lower())
        if loader is None:
            continue

        try:
            chunks = loader(path)
        except Exception as exc:  # noqa: BLE001 — один битый файл не должен ронять всё
            print(f"Пропущен {path}: {exc}", file=sys.stderr)
            continue

        result.extend(chunks)

    return result


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Извлечь текст из PDF/PPTX/DOCX в JSON.",
    )
    parser.add_argument("--src", type=Path, required=True, help="Папка с документами")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("result.json"),
        help="Куда писать JSON (по умолчанию result.json)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if not args.src.is_dir():
        print(f"Не папка или не существует: {args.src}", file=sys.stderr)
        return 1

    chunks = extract_all(args.src)

    with args.out.open("w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    print(f"Извлечено фрагментов: {len(chunks)} → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())