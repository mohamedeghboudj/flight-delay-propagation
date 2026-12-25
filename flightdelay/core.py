"""Run receipts, immutable local products and environment checks."""
import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import psutil

CONFIG = Path("configs/pilot.json")
C = json.loads(CONFIG.read_text())
ROOT = Path("work")
DATA = Path("data")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def verify():
    prefix = os.environ.get("CONDA_PREFIX", "")
    require(prefix and Path(sys.prefix).resolve() == Path(prefix).resolve()
            and os.environ.get("CONDA_DEFAULT_ENV") == "base", "Use conda run -n base")
    return {p.split("==")[0]: version(p.split("==")[0])
            for p in Path("requirements.txt").read_text().splitlines()}


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str, allow_nan=False), encoding="utf8")
    tmp.replace(path)


def code():
    return {p.name: sha(p) for p in sorted(Path("flightdelay").glob("*.py"))}


def run(stage, func):
    versions = verify()
    folder = ROOT / "runs" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + "-" + stage)
    folder.mkdir(parents=True)
    info = dict(stage=stage, start=now(), status="incomplete", commit=git("rev-parse", "HEAD"),
                config=sha(CONFIG), code=code(), seed=C["seed"], versions=versions,
                python=platform.python_version(), available=psutil.virtual_memory().available)
    receipt = folder / "run.json"
    print(folder, flush=True)
    save(receipt, info)
    try:
        func(folder, info)
        info["status"] = "complete"
    except Exception as error:
        info.update(status="failed", error=str(error)[:300])
        raise
    finally:
        mem = psutil.Process().memory_info()
        info.update(end=now(), peak_bytes=getattr(mem, "peak_wset", mem.rss))
        save(receipt, info)
    save(ROOT / (stage + ".json"), {"run": folder.as_posix(), "digest": sha(receipt)})


def prior(stage):
    pointer = json.loads((ROOT / (stage + ".json")).read_text())
    folder = Path(pointer["run"])
    receipt = folder / "run.json"
    info = json.loads(receipt.read_text())
    require(info["status"] == "complete" and sha(receipt) == pointer["digest"]
            and info["config"] == sha(CONFIG), "Stale or incomplete " + stage)
    return folder, info
