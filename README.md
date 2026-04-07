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
- `github_repo` — shallow `git clone --depth=1` + скачивание latest release assets
- атомарное обновление папки `latest`
- глобальные `settings` для хранилища, таймаутов и параллелизма
- конфиг в JSON/JSONC

## Запуск

```powershell
uv run python main.py validate config.example.jsonc
uv run python main.py run config.example.jsonc
uv run python main.py run config.example.jsonc --dry-run
uv run python main.py run config.json --jobs 4
```

По умолчанию target-ы запускаются параллельно с лимитом `settings.concurrency.jobs`.
CLI-флаг `--jobs` может временно переопределить это значение.
Текущие дефолты: `jobs = 4`, `timeout_seconds = 3`.

## Инициализация окружения

```powershell
uv sync
```

## Команды CLI

```powershell
uv run python main.py validate <config.json|config.jsonc>
uv run python main.py run <config.json|config.jsonc>
uv run python main.py run <config.json|config.jsonc> --dry-run
uv run python main.py run <config.json|config.jsonc> --jobs 5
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

## Формат конфига

- поддерживаются `JSON` и `JSONC`
- можно использовать как `config.json`, так и `config.jsonc`
- в `config.example.jsonc` показано, какие поля обязательные, а какие опциональные
- расширение `.json` тоже поддерживается для JSONC-содержимого, если удобнее хранить рабочий файл как `config.json`

## Дефолтные флаги wget

```text
--mirror
--convert-links
--page-requisites
--adjust-extension
--no-parent
--local-encoding=UTF-8
--remote-encoding=UTF-8
--wait=1
--timeout=<settings.network.timeout_seconds>
--random-wait
--execute robots=off
--restrict-file-names=windows
--no-verbose
```

## Примечания

- `crawl_site` в текущем MVP использует внешний `wget.exe` как backend, а не собственный crawler.
- Для кириллических URL/path `wget.exe` запускается с `--local-encoding=UTF-8` и `--remote-encoding=UTF-8`.
- Код выхода `wget.exe = 8` считается нефатальным: если файлы скачаны, backup сохраняется.
- По умолчанию в `wget.extra_args` используется `--no-verbose`. Если `extra_args` указаны в target, они полностью заменяют дефолтный список, а не дополняют его.
- `settings.concurrency.jobs` ограничивает число одновременно выполняемых target-ов, а не количество внутренних соединений внутри одного `wget`-процесса.
- `settings.network.timeout_seconds` сейчас используется как сетевой timeout для `wget` и GitHub HTTP-запросов.
- Latest release скачивается через GitHub API без авторизации, поэтому возможны rate limits при очень частом запуске.
