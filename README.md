# netarchive

Локальный CLI для бэкапа сайтов через `wget.exe` и публичных GitHub-репозиториев.

Проект использует `uv` для запуска и управления окружением.

## Системные зависимости

- `uv`
- `git`
- `wget.exe`

Важно: в PowerShell нужно использовать именно `wget.exe`, потому что `wget` там часто является алиасом `Invoke-WebRequest`.

## Что умеет MVP

- `crawl_site` — рекурсивный бэкап сайта через `wget.exe`
- `github_repo` — `git clone --depth=1` + скачивание latest release assets
- атомарное обновление папки `latest`
- глобальные `settings` для хранилища, таймаутов и параллелизма
- конфиг в JSON

## Запуск

```powershell
uv run python main.py validate config.example.json
uv run python main.py run config.example.json
uv run python main.py run config.example.json --dry-run
uv run python main.py run config.json --jobs 4
```

По умолчанию target-ы запускаются параллельно с лимитом `settings.concurrency.jobs`.
CLI-флаг `--jobs` может временно переопределить это значение.
Текущий рекомендуемый дефолт: `jobs = 4`, `timeout_seconds = 3`.

## Инициализация окружения

```powershell
uv sync
```

## Команды CLI

```powershell
uv run python main.py validate <config.json>
uv run python main.py run <config.json>
uv run python main.py run <config.json> --dry-run
uv run python main.py run <config.json> --jobs 5
```

## Структура хранения

```text
backups/
  <relative-path>/
    latest/
```

Обновление идёт через временную папку. Старый `latest` удаляется только после успешной сборки нового.

`relative_path` задаётся у каждого target в конфиге и считается относительно `settings.storage.root_dir`.

## Пример settings

```json
{
  "settings": {
    "storage": {
      "root_dir": "backups"
    },
    "network": {
      "timeout_seconds": 3
    },
    "concurrency": {
      "jobs": 4
    }
  }
}
```

- `settings.storage.root_dir` — корневая директория бэкапов
- `settings.network.timeout_seconds` — сетевой таймаут для `wget` и GitHub HTTP-запросов, сейчас `3` секунды
- `settings.concurrency.jobs` — сколько target-ов можно выполнять параллельно, сейчас `4`

## Пример target

```json
{
  "type": "crawl_site",
  "name": "docs-site",
  "relative_path": "sites/docs-site",
  "url": "https://example.org/docs/",
  "domains": ["example.org"]
}
```

## Пример target для GitHub

```json
{
  "type": "github_repo",
  "name": "tool-repo",
  "relative_path": "repos/tool-repo",
  "repo": "owner/repo"
}
```

## Дефолтные флаги wget

```text
--mirror
--convert-links
--page-requisites
--adjust-extension
--no-parent
--wait=1
--timeout=<settings.network.timeout_seconds>
--random-wait
--execute robots=off
--restrict-file-names=windows
```

## Примечания

- `crawl_site` в текущем MVP использует внешний `wget.exe` как backend, а не собственный crawler.
- `settings.concurrency.jobs` ограничивает число одновременно выполняемых target-ов, а не количество внутренних соединений внутри одного `wget`-процесса.
- `settings.network.timeout_seconds` сейчас используется как общий timeout для сетевых операций и внешних команд.
- Latest release скачивается через GitHub API без авторизации, поэтому возможны rate limits при очень частом запуске.
