# AGENTS.md

## Назначение проекта

`netarchive` — локальный CLI-инструмент для резервного копирования:

- сайтов через `wget.exe`
- публичных GitHub-репозиториев через `git clone` и скачивание `latest release`

## Текущее состояние MVP

Поддерживаются два типа целей:

1. `crawl_site`
2. `github_repo`

Конфигурация хранится в JSON/JSONC.
Поддерживаются оба имени рабочего конфига: `config.json` и `config.jsonc`.
Рабочий конфиг (`config.json` или `config.jsonc`) не должен коммититься в репозиторий.

Глобальные настройки лежат в секции `settings`:

- `settings.storage.root_dir`
- `settings.network.timeout_seconds`
- `settings.concurrency.jobs`

## Важные принципы

- Бэкапы пишутся в путь: `settings.storage.root_dir / relative_path / latest`
- Сначала данные скачиваются во временную директорию
- Старый `latest` заменяется только после успешного завершения
- Для сайтов в PowerShell нужно использовать именно `wget.exe`, а не `wget`
- Для `crawl_site` в MVP используется внешний `wget.exe`, а не собственный crawler
- Target-ы могут выполняться параллельно, лимит задаётся через `settings.concurrency.jobs`

## Структура проекта

- `main.py` — entrypoint
- `netarchive/cli.py` — CLI
- `netarchive/config.py` — парсинг и валидация конфига
- `netarchive/runner.py` — выполнение backup-задач
- `config.example.jsonc` — пример конфига
- `README.md` — краткая документация

## Практические правила для изменений

- не хранить реальные сайты и приватные данные в `config.example.jsonc`
- не коммитить `config.json` и `config.jsonc`
- не коммитить содержимое `backups/`
- при изменении схемы конфига обновлять:
  - `netarchive/config.py`
  - `config.example.jsonc`
  - `README.md`

## Как проверять изменения

Минимум:

```powershell
uv run python main.py validate config.example.jsonc
uv run python main.py run config.example.jsonc --dry-run
```

При наличии рабочего локального конфига дополнительно:

```powershell
uv run python main.py validate config.json
uv run python main.py validate config.jsonc
```
