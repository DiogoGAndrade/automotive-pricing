"""Polite, streaming downloads with a reproducible manifest of SHA-256 hashes."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

from . import config

USER_AGENT = "automotive-pricing-research/0.1"
RETRY_STATUS = {429, 500, 502, 503, 504}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_manifest(path: Path | None = None) -> dict:
    path = path or config.MANIFEST
    if not path.exists():
        return {"files": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def record(dest: Path, url: str, params: dict | None, extra: dict | None = None) -> dict:
    """Add one downloaded file to the manifest, keyed by its repository-relative path."""
    manifest = load_manifest()
    key = dest.relative_to(config.ROOT).as_posix()
    entry = {
        "url": url,
        "params": params or {},
        "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
        **(extra or {}),
    }
    manifest["files"][key] = entry
    config.MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    config.MANIFEST.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return entry


def fetch(
    url: str,
    dest: Path,
    params: dict | None = None,
    *,
    overwrite: bool = False,
    attempts: int = 4,
    timeout: int = 600,
    extra: dict | None = None,
) -> Path:
    """Stream ``url`` into ``dest``. Existing files are kept unless ``overwrite`` is set."""
    if dest.exists() and not overwrite:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".part")
    for attempt in range(1, attempts + 1):
        try:
            with requests.get(
                url,
                params=params,
                headers={"User-Agent": USER_AGENT},
                stream=True,
                timeout=timeout,
            ) as response:
                if response.status_code in RETRY_STATUS and attempt < attempts:
                    time.sleep(5 * attempt)
                    continue
                response.raise_for_status()
                with open(partial, "wb") as handle:
                    for block in response.iter_content(chunk_size=1 << 18):
                        handle.write(block)
            break
        except (requests.ConnectionError, requests.Timeout):
            if attempt == attempts:
                raise
            time.sleep(5 * attempt)
    partial.replace(dest)
    record(dest, url, params, extra)
    return dest
