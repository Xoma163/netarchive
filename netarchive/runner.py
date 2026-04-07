from __future__ import annotations

import asyncio
import json
import shutil
import urllib.error
import urllib.request
import zipfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .config import AppConfig, CrawlSiteTarget, GithubRepoTarget, SettingsConfig


async def run_all_targets(
    config: AppConfig, dry_run: bool = False, jobs: int = 3
) -> int:
    root_dir = Path(config.settings.storage.root_dir)
    root_dir.mkdir(parents=True, exist_ok=True)

    print(f"Running {len(config.targets)} target(s) with jobs={jobs}")
    semaphore = asyncio.Semaphore(jobs)
    tasks = [
        asyncio.create_task(
            run_target_with_semaphore(
                target=target,
                settings=config.settings,
                root_dir=root_dir,
                dry_run=dry_run,
                semaphore=semaphore,
            )
        )
        for target in config.targets
    ]
    results = await asyncio.gather(*tasks)
    failures = sum(1 for ok in results if not ok)

    if failures:
        print(f"\nCompleted with {failures} failed target(s).")
        return 1

    print("\nAll targets completed successfully.")
    return 0


async def run_target_with_semaphore(
    target: CrawlSiteTarget | GithubRepoTarget,
    settings: SettingsConfig,
    root_dir: Path,
    dry_run: bool,
    semaphore: asyncio.Semaphore,
) -> bool:
    async with semaphore:
        print(f"\n=== {target.name} ({target.type}) ===")
        try:
            await run_target(
                target=target,
                settings=settings,
                root_dir=root_dir,
                dry_run=dry_run,
            )
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"[{target.name}] FAILED: {exc}")
            return False


async def run_target(
    target: CrawlSiteTarget | GithubRepoTarget,
    settings: SettingsConfig,
    root_dir: Path,
    dry_run: bool,
) -> None:
    target_root = root_dir / Path(target.relative_path)
    latest_dir = target_root / "latest"
    tmp_dir = target_root / f".tmp-{utc_timestamp()}"
    target_root.mkdir(parents=True, exist_ok=True)

    if dry_run:
        print(f"[{target.name}] Would build backup in: {tmp_dir}")
        print(f"[{target.name}] Would replace latest dir: {latest_dir}")
        if isinstance(target, CrawlSiteTarget):
            print(f"[{target.name}] Command:")
            print(
                " ".join(
                    build_wget_command(
                        target=target,
                        tmp_dir=tmp_dir,
                        timeout_seconds=settings.network.timeout_seconds,
                    )
                )
            )
        else:
            print(
                f"[{target.name}] Would clone repo: https://github.com/{target.repo}.git"
            )
            if target.release.download_latest:
                print(f"[{target.name}] Would download latest GitHub release")
        return

    if tmp_dir.exists():
        await asyncio.to_thread(shutil.rmtree, tmp_dir)
    await asyncio.to_thread(tmp_dir.mkdir, parents=True, exist_ok=True)

    try:
        if isinstance(target, CrawlSiteTarget):
            await run_crawl_site(target, tmp_dir, settings.network.timeout_seconds)
        else:
            await run_github_repo(target, tmp_dir, settings.network.timeout_seconds)
        await asyncio.to_thread(write_metadata, target, tmp_dir)
        await asyncio.to_thread(replace_latest, latest_dir, tmp_dir)
    except Exception:
        if tmp_dir.exists():
            await asyncio.to_thread(shutil.rmtree, tmp_dir, True)
        raise


async def run_crawl_site(
    target: CrawlSiteTarget,
    tmp_dir: Path,
    timeout_seconds: int,
) -> None:
    command = build_wget_command(target, tmp_dir, timeout_seconds)
    print(f"[{target.name}] Running:")
    print(" ".join(command))
    # wget exit code 8 means server-side HTTP errors happened for some URLs,
    # but the mirror may still be mostly downloaded and usable.
    await run_command(command, allowed_exit_codes={0, 8})


def build_wget_command(
    target: CrawlSiteTarget,
    tmp_dir: Path,
    timeout_seconds: int,
) -> list[str]:
    command = [
        "wget.exe",
        "--mirror",
        "--convert-links",
        "--page-requisites",
        "--adjust-extension",
        "--no-parent",
        "--local-encoding=UTF-8",
        "--remote-encoding=UTF-8",
        f"--directory-prefix={tmp_dir}",
        f"--wait={target.wget.wait_seconds}",
        f"--timeout={timeout_seconds}",
        f"--restrict-file-names={target.wget.restrict_file_names}",
        f"--domains={','.join(target.domains)}",
    ]
    if target.wget.random_wait:
        command.append("--random-wait")
    if target.wget.robots_off:
        command.extend(["--execute", "robots=off"])
    command.extend(target.wget.extra_args)
    command.append(target.url)
    return command


async def run_github_repo(
    target: GithubRepoTarget,
    tmp_dir: Path,
    timeout_seconds: int,
) -> None:
    repo_dir = tmp_dir / "repo"
    release_dir = tmp_dir / "release"
    clone_url = f"https://github.com/{target.repo}.git"
    clone_command = [
        "git",
        "clone",
        "--depth=1",
        clone_url,
        str(repo_dir),
    ]
    print(f"[{target.name}] Running:")
    print(" ".join(clone_command))
    await run_command(clone_command)

    if target.release.download_latest:
        await asyncio.to_thread(release_dir.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(
            download_latest_release,
            target.repo,
            release_dir,
            target.release.extract,
            target.name,
            timeout_seconds,
        )


def download_latest_release(
    repo: str,
    dest_dir: Path,
    extract: bool,
    target_name: str,
    timeout_seconds: int,
) -> None:
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    request = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "netarchive/0.1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            print(
                f"[{target_name}] No latest release found; skipping release download."
            )
            return
        raise

    (dest_dir / "release.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    assets = payload.get("assets", [])
    if not assets:
        print(f"[{target_name}] Latest release has no assets.")
        return

    assets_dir = dest_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    for asset in assets:
        name = asset.get("name")
        url = asset.get("browser_download_url")
        if not name or not url:
            continue
        file_path = assets_dir / name
        print(f"[{target_name}] Downloading release asset: {name}")
        with urllib.request.urlopen(url, timeout=timeout_seconds) as response:
            file_path.write_bytes(response.read())
        if extract and zipfile.is_zipfile(file_path):
            extract_dir = assets_dir / f"{name}.extracted"
            with zipfile.ZipFile(file_path) as archive:
                archive.extractall(extract_dir)


async def run_command(
    command: list[str], allowed_exit_codes: set[int] | None = None
) -> None:
    if allowed_exit_codes is None:
        allowed_exit_codes = {0}
    process = await asyncio.create_subprocess_exec(*command)
    return_code = await process.wait()
    if return_code not in allowed_exit_codes:
        raise RuntimeError(f"command failed with exit code {return_code}: {command[0]}")


def write_metadata(target: CrawlSiteTarget | GithubRepoTarget, tmp_dir: Path) -> None:
    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target": asdict(target),
    }
    (tmp_dir / "_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def replace_latest(latest_dir: Path, tmp_dir: Path) -> None:
    backup_dir = latest_dir.with_name(f".previous-{utc_timestamp()}")
    if backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)

    if latest_dir.exists():
        latest_dir.replace(backup_dir)

    tmp_dir.replace(latest_dir)

    if backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
