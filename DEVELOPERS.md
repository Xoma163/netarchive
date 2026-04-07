# DEVELOPERS.md

## Для разработчиков

Этот файл описывает договорённости по разработке проекта `netarchive`.

## Цели MVP

- простой локальный CLI
- ручной запуск
- JSON/JSONC-конфиг
- атомарное обновление каталога `latest`
- поддержка `crawl_site` и `github_repo`

## Что считается корректным поведением

### `crawl_site`

- строится команда для `wget.exe`
- используется зеркалирование сайта с локально пригодными ссылками
- директория назначения берётся из `relative_path`
- timeout берётся из `settings.network.timeout_seconds`

### `github_repo`

- выполняется `git clone --depth=1`
- при включённой опции скачивается `latest release`
- если релиза нет, это не должно ломать весь target
- HTTP-запросы к GitHub должны учитывать `settings.network.timeout_seconds`

## Конвенции по коду

- держать код простым и без лишних зависимостей
- по возможности использовать стандартную библиотеку Python
- валидацию конфига держать централизованно в `netarchive/config.py`
- код исполнения держать в `netarchive/runner.py`
- новые типы target добавлять так, чтобы не ломать текущую схему
- если меняется поведение CLI или конфигурации, синхронно обновлять README и служебные `.md`

## Конвенции по конфигу

Поддерживаются оба имени рабочего конфига:

- `config.json`
- `config.jsonc`

Оба файла могут содержать обычный JSON или JSONC с комментариями.

Глобальные параметры находятся в `settings`:

- `settings.storage.root_dir`
- `settings.network.timeout_seconds`
- `settings.concurrency.jobs`

`settings.concurrency.jobs` — это лимит одновременно выполняемых target-ов.

У каждого target должны быть:

- `type`
- `name`
- `relative_path`

`relative_path` должен быть относительным путём внутри `settings.storage.root_dir`.

## Что желательно улучшить дальше

- запуск одного target по имени
- логирование в файлы
- retries и таймауты
- поддержка приватных GitHub-репозиториев
- третий тип источников
- расписание запусков

## Перед коммитом желательно проверить

```powershell
uv run python main.py validate config.example.jsonc
uv run python main.py run config.example.jsonc --dry-run
```
