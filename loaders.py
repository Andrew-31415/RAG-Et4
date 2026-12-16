"""loaders.py — загрузчики документов: PDF, PPTX, DOCX (A6).

Каждая функция возвращает список словарей {source, location, text}.
"""

from pathlib import Path

import docx
import pymupdf  # pymupdf
from docx.document import Document as DocxDocument
from pptx import Presentation


def _clean(text: str) -> str:
    """Схлопывает лишние пробелы и обрезает края."""
    return " ".join(text.split()).strip()


# ---------- PPTX ----------
def load_pptx(path: Path) -> list[dict]:
    """Слайд = один элемент. Заголовок + текст + таблицы + заметки."""
    prs = Presentation(path)
    result: list[dict] = []

    for i, slide in enumerate(prs.slides, start=1):
        parts: list[str] = []

        # заголовок слайда (если есть)
        title = slide.shapes.title
        if title is not None and title.has_text_frame:
            t = _clean(title.text_frame.text)
            if t:
                parts.append(f"Заголовок: {t}")

        # весь текст со слайда (кроме заголовка — он уже добавлен)
        for shape in slide.shapes:
            if shape == title:
                continue
            if shape.has_text_frame:
                t = _clean(shape.text_frame.text)
                if t:
                    parts.append(t)
            if shape.has_table:
                for row in shape.table.rows:
                    cells = [_clean(c.text) for c in row.cells]
                    line = " | ".join(c for c in cells if c)
                    if line:
                        parts.append(line)

        # заметки докладчика
        if slide.has_notes_slide:
            notes = _clean(slide.notes_slide.notes_text_frame.text)
            if notes:
                parts.append(f"Комментарии: {notes}")

        if parts:
            result.append({
                "source": str(path),
                "location": f"слайд {i}",
                "text": "\n".join(parts),
            })

    return result


# ---------- DOCX ----------
def load_docx(path: Path) -> list[dict]:
    """Абзацы с привязкой к текущему заголовку. Заголовок = новый элемент."""
    document: DocxDocument = docx.Document(path)
    result: list[dict] = []
    current_heading: str | None = None
    buffer: list[str] = []

    def flush():
        if buffer:
            result.append({
                "source": str(path),
                "location": current_heading or "начало документа",
                "text": "\n".join(buffer),
            })
            buffer.clear()

    for para in document.paragraphs:
        text = _clean(para.text)
        if not text:
            continue

        style = (para.style.name or "").lower()
        if style.startswith("heading"):
            # новый заголовок — закрываем предыдущий блок
            flush()
            current_heading = text
        else:
            buffer.append(text)

    flush()
    return result


# ---------- PDF ----------
def load_pdf(path: Path) -> list[dict]:
    """Текст постранично. Страница = один элемент."""
    result: list[dict] = []
    with pymupdf.open(path) as pdf:
        for i, page in enumerate(pdf, start=1):
            text = _clean(page.get_text("text"))
            if text:
                result.append({
                    "source": str(path),
                    "location": f"страница {i}",
                    "text": text,
                })
    return result


# ---------- Проверка ----------
if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    samples = base / "CheckFiles"   # положите сюда тестовые файлы

    for loader, pattern in [
        (load_pdf, "*.pdf"),
        (load_pptx, "*.pptx"),
        (load_docx, "*.docx"),
    ]:
        for file in samples.glob(pattern):
            chunks = loader(file)
            print(f"\n=== {file.name}: {len(chunks)} элементов ===")
            for chunk in chunks[:10]:
                print(f"[{chunk['location']}] {chunk['text'][:100]}...")