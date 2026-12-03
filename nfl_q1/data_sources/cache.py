"""Local download cache with source URL, retrieval timestamp and SHA-256 provenance."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

USER_AGENT = "aita-nfl-q1-research/0.2"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_cached(url: str, dest: Path, refresh: bool = False, timeout: float = 180.0) -> dict:
    """Download url to dest once; return provenance {url, path, retrieved_at_utc, sha256, bytes, cached}."""
    meta_path = dest.with_name(dest.name + ".source.json")
    if dest.exists() and meta_path.exists() and not refresh:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("sha256") == sha256_file(dest):
            return {**meta, "cached": True}
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as f:
        status = resp.status
        while chunk := resp.read(1 << 20):
            f.write(chunk)
    os.replace(tmp, dest)
    meta = {"url": url, "path": dest.as_posix(), "retrieved_at_utc": utc_now(), "http_status": status,
            "sha256": sha256_file(dest), "bytes": dest.stat().st_size}
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return {**meta, "cached": False}
