"""Build a demo-only evidence ZIP. No secrets or market prices included."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def export_demo(payload: dict, path: Path) -> Path:
    if payload.get("mode") != "SYNTHETIC_DEMO" or payload.get("eligible_for_wager") is not False:
        raise ValueError("Only synthetic, ineligible handoffs are supported in v0.1")
    raw = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode()
    manifest = {"schema_version": "0.1.0", "mode": "SYNTHETIC_DEMO", "eligible_for_wager": False,
                "files": {"forecast.json": hashlib.sha256(raw).hexdigest()}}
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as z:
        z.writestr("forecast.json", raw)
        z.writestr("manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return path
