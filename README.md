# RAG с нуля — Этап 4: RAG вручную

Учебный проект по сборке RAG-системы без фреймворков (LangChain/LlamaIndex).
Цель этапа — пройти все шаги RAG «вручную»: от документов до ответа со ссылками на источник.

## Что уже сделано

- [x] 4.1 Корпус документов (PDF, PPTX, DOCX) в папках-«отделах»
- [x] 4.2 Права доступа: `access.yaml`, `users.yaml`, `access.py`
- [x] 4.3 20 тестовых вопросов (`questions.jsonl`)
- [x] 4.4 Чанкер по типу файла (`chunker.py`)
- [x] 4.5 Формат чанка: `{id, source, location, text, allowed_groups}`

## Установка

1. Клонировать репозиторий:

    git clone git@github.com:Andrew-31415/RAG-Et4.git
    cd RAG-Et4

2. Создать окружение и установить зависимости:

    uv sync

3. Создать `.env` (по образцу `.env.example`):

    LLM_BASE_URL=...
    LLM_API_KEY=...
    CHAT_MODEL=...
    EMBED_MODEL=...

4. Сгенерировать учебный корпус (если папки `corpus/` нет):

    uv run python make_corpus.py

## Запуск

### 1. Извлечение текста из корпуса → `corpus.json`

    uv run python main.py --src corpus --out corpus.json

Результат: список фрагментов `{source, location, text}` (277 фрагментов на текущем корпусе).

### 2. Чанкинг → `chunks.jsonl`

    uv run python chunker.py

Результат: чанки `{id, source, location, text, allowed_groups}` (по одному на строку).

### 3. Проверка прав

    from access import user_groups, allowed_folders, folder_allowed_groups_for_source

    print(user_groups("ivan"))
    print(sorted(allowed_folders("ivan")))
    print(folder_allowed_groups_for_source("hr/onboarding.docx"))
    print(folder_allowed_groups_for_source("scrap/minerals/yearbook.pdf"))
    print(user_groups("unknown"))

## Права доступа

### `access.yaml` — папка → группы

    folders:
      hr: [hr]
      finance: [finance]
      tech: [tech]
      scrap: [researchers, analysts]

### `users.yaml` — пользователь → группы

    users:
      ivan: [hr, finance]
      maria: [tech, analysts]
      petr: [researchers, analysts]

Правила:

- пользователь видит папку, если хотя бы одна его группа есть в списке групп папки;
- неизвестный пользователь → пустой набор папок (fail-closed);
- доступ к `scrap` единый для `researchers` и `analysts`; вложенные `Бардин/` и `minerals/` отдельно не разграничиваются.

Нормализация путей: `access.py` приводит `source` к виду `hr/onboarding.docx` (убирает префикс `corpus/`, заменяет `\` на `/`).

## Корпус

Документы разной тематики в папках-«отделах». Три папки сгенерированы скриптом `make_corpus.py`, `scrap/` — реальные документы.

| Папка | Тематика | Форматы | Источник |
|---|---|---|---|
| `hr/` | политики, онбординг, отпуска, дресс-код | DOCX, PDF, PPTX | сгенерирована `make_corpus.py` |
| `finance/` | бюджетирование, отчёты, налоги, счета | DOCX, PDF, PPTX | сгенерирована `make_corpus.py` |
| `tech/` | архитектура, API, деплой, тестирование | DOCX, PDF, PPTX | сгенерирована `make_corpus.py` |
| `scrap/Бардин/` | реальные документы (кириллица в имени) | PDF/DOCX | реальные документы |
| `scrap/minerals/` | Minerals Yearbook (USGS) — производство металлов | PDF | реальные документы |

Учебные папки (`hr/`, `finance/`, `tech/`) создаются скриптом `make_corpus.py` — их можно пересоздать. Реальные (`scrap/`) в скрипт не входят и в репозиторий не коммитятся.

### «Трудные» файлы

- `finance/budget_plan.pptx` — без заметок докладчика (`has_notes_slide = False`)
- `finance/salary_table.pdf` — PDF с таблицей (структура теряется при извлечении)
- `tech/scanned_doc.pdf` — скан (текстового слоя нет → `load_pdf` возвращает `[]`)

## Наблюдения по извлечению

- PDF-скан: `page.get_text()` возвращает пустую строку → `load_pdf` → `[]`. Для сканов нужен OCR (вне этапа 4).
- PDF с таблицей: текст извлекается построчно, границы ячеек теряются. Для таблиц — `pdfplumber` или `get_text("blocks")`.
- PPTX без заметок: `has_notes_slide = False`, блок «Заметки» не добавляется.
- DOCX до первого заголовка: `location = "начало документа"`.
- Кириллица в путях (`Бардин/`): работает корректно; для `git status` — `git config --global core.quotepath false`.
- PDF-генерация: `pymupdf` без `fontfile` не пишет кириллицу (`?`); исправлено указанием `arial.ttf`.

## Тестовые вопросы (`questions.jsonl`)

20 вопросов в формате JSONL: `{"question", "reference_answer", "source", "user"}`.

- покрывают все отделы (`hr`, `finance`, `tech`, `scrap`);
- пользователи: `ivan` (10), `maria` (8), `petr` (2);
- есть вопросы вне корпуса (`source: null`) — ожидается «нет данных»;
- есть ловушка по правам (вопрос, где документ есть, но у пользователя нет доступа).

## Чанкер (`chunker.py`)

- вход: `corpus.json` (277 фрагментов);
- выход: `chunks.jsonl` — `{id, source, location, text, allowed_groups}`;
- DOCX — по абзацам/разделам; PDF — страница; PPTX — слайд;
- длинные тексты режутся с перекрытием (`MAX_CHARS = 800`, `OVERLAP_CHARS = 100`);
- `allowed_groups` берутся через `access.folder_allowed_groups_for_source`;
- `id` — `chunk-00001`, `chunk-00002`, ...

## План этапа 4 (осталось)

- [ ] 4.6 Эмбеддинги пачками → `.npy` + `.jsonl`; хэш файла против пересчёта
- [ ] 4.7 `ask.py --user <id>`: фильтр по группам → top-k
- [ ] 4.8 Печать найденных фрагментов и score до вызова LLM
- [ ] 4.9 Промпт: только по контексту, со ссылками, «нет данных» при отсутствии ответа
- [ ] 4.10 Эксперименты: размер чанка 300/800/1500; top-k 3/5/10; BM25 + векторный поиск
- [ ] 4.11 Автопроверка прав: один вопрос от разных групп → разные источники

## Итог этапа

Нужный документ в top-5 минимум в 15 из 20 вопросов; вопрос вне корпуса → «нет данных»; утечек по правам — ноль.

## Используемые библиотеки

- `python-docx` — DOCX
- `python-pptx` — PPTX
- `pymupdf` — PDF
- `pyyaml` — `access.yaml`, `users.yaml`
- `httpx` — HTTP к LLM/эмбеддингам
- `openai` — SDK
- `python-dotenv` — `.env`
- `pydantic` — валидация
- `numpy` — косинусное сходство