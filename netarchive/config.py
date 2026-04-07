from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


class ConfigError(ValueError):
    pass


@dataclass
class StorageConfig:
    root_dir: str


@dataclass
class NetworkConfig:
    timeout_seconds: int = 3


@dataclass
class ConcurrencyConfig:
    jobs: int = 4


@dataclass
class SettingsConfig:
    storage: StorageConfig
    network: NetworkConfig = field(default_factory=NetworkConfig)
    concurrency: ConcurrencyConfig = field(default_factory=ConcurrencyConfig)


@dataclass
class WgetConfig:
    wait_seconds: int = 1
    random_wait: bool = True
    robots_off: bool = True
    restrict_file_names: str = "windows"
    extra_args: list[str] = field(default_factory=lambda: ["--no-verbose"])


@dataclass
class CrawlSiteTarget:
    type: str
    name: str
    relative_path: str
    url: str
    domains: list[str]
    wget: WgetConfig = field(default_factory=WgetConfig)


@dataclass
class ReleaseConfig:
    download_latest: bool = True
    extract: bool = False


@dataclass
class GithubRepoTarget:
    type: str
    name: str
    relative_path: str
    repo: str
    release: ReleaseConfig = field(default_factory=ReleaseConfig)


Target = CrawlSiteTarget | GithubRepoTarget


@dataclass
class AppConfig:
    version: int
    settings: SettingsConfig
    targets: list[Target]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_config(path: Path) -> AppConfig:
    raw = parse_jsonc(path.read_text(encoding="utf-8"))
    return parse_config(raw)


def parse_jsonc(text: str) -> dict[str, Any]:
    return json.loads(strip_trailing_commas(strip_json_comments(text)))


def strip_json_comments(text: str) -> str:
    result: list[str] = []
    in_string = False
    escaped = False
    i = 0

    while i < len(text):
        char = text[i]
        next_char = text[i + 1] if i + 1 < len(text) else ""

        if in_string:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue

        if char == '"':
            in_string = True
            result.append(char)
            i += 1
            continue

        if char == "/" and next_char == "/":
            i += 2
            while i < len(text) and text[i] not in "\r\n":
                i += 1
            continue

        if char == "/" and next_char == "*":
            i += 2
            while i + 1 < len(text) and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue

        result.append(char)
        i += 1

    return "".join(result)


def strip_trailing_commas(text: str) -> str:
    result: list[str] = []
    in_string = False
    escaped = False
    i = 0

    while i < len(text):
        char = text[i]

        if in_string:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue

        if char == '"':
            in_string = True
            result.append(char)
            i += 1
            continue

        if char == ",":
            j = i + 1
            while j < len(text) and text[j] in " \t\r\n":
                j += 1
            if j < len(text) and text[j] in "]}":
                i += 1
                continue

        result.append(char)
        i += 1

    return "".join(result)


def parse_config(raw: dict[str, Any]) -> AppConfig:
    if raw.get("version") != 1:
        raise ConfigError("Only config version 1 is supported")

    settings_raw = raw.get("settings")
    if not isinstance(settings_raw, dict):
        raise ConfigError("settings object is required")

    storage_raw = settings_raw.get("storage")
    if not isinstance(storage_raw, dict):
        raise ConfigError("settings.storage object is required")

    root_dir = storage_raw.get("root_dir")
    if not isinstance(root_dir, str) or not root_dir.strip():
        raise ConfigError("settings.storage.root_dir must be a non-empty string")

    network_raw = settings_raw.get("network", {})
    if not isinstance(network_raw, dict):
        raise ConfigError("settings.network must be an object")
    timeout_seconds = int(network_raw.get("timeout_seconds", 3))
    if timeout_seconds < 1:
        raise ConfigError("settings.network.timeout_seconds must be >= 1")

    concurrency_raw = settings_raw.get("concurrency", {})
    if not isinstance(concurrency_raw, dict):
        raise ConfigError("settings.concurrency must be an object")
    jobs = int(concurrency_raw.get("jobs", 4))
    if jobs < 1:
        raise ConfigError("settings.concurrency.jobs must be >= 1")

    targets_raw = raw.get("targets")
    if not isinstance(targets_raw, list) or not targets_raw:
        raise ConfigError("targets must be a non-empty array")

    targets: list[Target] = []
    seen_names: set[str] = set()
    for item in targets_raw:
        target = parse_target(item)
        if target.name in seen_names:
            raise ConfigError(f"Duplicate target name: {target.name}")
        seen_names.add(target.name)
        targets.append(target)

    return AppConfig(
        version=1,
        settings=SettingsConfig(
            storage=StorageConfig(root_dir=root_dir.strip()),
            network=NetworkConfig(timeout_seconds=timeout_seconds),
            concurrency=ConcurrencyConfig(jobs=jobs),
        ),
        targets=targets,
    )


def parse_target(raw: dict[str, Any]) -> Target:
    if not isinstance(raw, dict):
        raise ConfigError("Each target must be an object")

    target_type = raw.get("type")
    if target_type == "crawl_site":
        return parse_crawl_site_target(raw)
    if target_type == "github_repo":
        return parse_github_repo_target(raw)
    raise ConfigError(f"Unsupported target type: {target_type}")


def parse_crawl_site_target(raw: dict[str, Any]) -> CrawlSiteTarget:
    name = require_non_empty_string(raw, "name")
    relative_path = require_relative_path(raw, "relative_path")
    url = require_url(raw, "url")
    domains = raw.get("domains")
    if (
        not isinstance(domains, list)
        or not domains
        or not all(isinstance(v, str) and v.strip() for v in domains)
    ):
        raise ConfigError(
            f"crawl_site '{name}': domains must be a non-empty string array"
        )

    wget_raw = raw.get("wget", {})
    if not isinstance(wget_raw, dict):
        raise ConfigError(f"crawl_site '{name}': wget must be an object")

    restrict = wget_raw.get("restrict_file_names", "windows")
    if restrict not in {"windows", "unix", "nocontrol"}:
        raise ConfigError(
            f"crawl_site '{name}': wget.restrict_file_names must be windows/unix/nocontrol"
        )

    extra_args = wget_raw.get("extra_args", ["--no-verbose"])
    if not isinstance(extra_args, list) or not all(
        isinstance(v, str) for v in extra_args
    ):
        raise ConfigError(
            f"crawl_site '{name}': wget.extra_args must be an array of strings"
        )

    return CrawlSiteTarget(
        type="crawl_site",
        name=name,
        relative_path=relative_path,
        url=url,
        domains=[d.strip() for d in domains],
        wget=WgetConfig(
            wait_seconds=int(wget_raw.get("wait_seconds", 1)),
            random_wait=bool(wget_raw.get("random_wait", True)),
            robots_off=bool(wget_raw.get("robots_off", True)),
            restrict_file_names=restrict,
            extra_args=extra_args,
        ),
    )


def parse_github_repo_target(raw: dict[str, Any]) -> GithubRepoTarget:
    name = require_non_empty_string(raw, "name")
    relative_path = require_relative_path(raw, "relative_path")
    repo = normalize_repo_ref(require_non_empty_string(raw, "repo"))

    release_raw = raw.get("release", {})
    if not isinstance(release_raw, dict):
        raise ConfigError(f"github_repo '{name}': release must be an object")

    return GithubRepoTarget(
        type="github_repo",
        name=name,
        relative_path=relative_path,
        repo=repo,
        release=ReleaseConfig(
            download_latest=bool(release_raw.get("download_latest", True)),
            extract=bool(release_raw.get("extract", False)),
        ),
    )


def normalize_repo_ref(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme and parsed.netloc:
        if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
            raise ConfigError(f"Unsupported GitHub host: {parsed.netloc}")
        path = parsed.path.strip("/")
        parts = [p for p in path.split("/") if p]
        if len(parts) < 2:
            raise ConfigError(f"Invalid GitHub URL: {value}")
        return f"{parts[0]}/{parts[1]}"

    parts = [p for p in value.strip("/").split("/") if p]
    if len(parts) != 2:
        raise ConfigError(f"repo must be 'owner/repo' or GitHub URL, got: {value}")
    return f"{parts[0]}/{parts[1]}"


def require_non_empty_string(raw: dict[str, Any], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key} must be a non-empty string")
    return value.strip()


def require_url(raw: dict[str, Any], key: str) -> str:
    value = require_non_empty_string(raw, key)
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigError(f"{key} must be a valid http/https URL")
    return value


def require_relative_path(raw: dict[str, Any], key: str) -> str:
    value = require_non_empty_string(raw, key)
    path = Path(value)
    if path.is_absolute():
        raise ConfigError(f"{key} must be a relative path")
    if any(part in {"", ".", ".."} for part in path.parts):
        raise ConfigError(f"{key} must not contain empty segments, '.' or '..'")
    return path.as_posix()
