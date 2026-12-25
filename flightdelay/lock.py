"""Single-use local receipt for the final out-of-time suite."""
import json
import subprocess
import sys
from pathlib import Path

from .core import C, CONFIG, ROOT, code, git, now, prior, require, save, sha
from .prepare import fingerprints

LOCK = ROOT / "frozen"
_ACTIVE = None


def authorize(release):
    if release is None or release is not _ACTIVE:
        raise PermissionError("March locked")


def validate(record, digest, files, revision):
    require(record["config"] == digest and record["code"] == files and
            record["revision"] == revision, "Frozen code, configuration or revision changed")


def clean():
    require(not git("status","--porcelain"), "Review and commit relevant changes before freeze")
    require(not git("ls-files","--","data","work","private","artifacts"), "Private path tracked")


def freeze(folder, info):
    clean()
    require(not LOCK.exists(), "Already frozen")
    from .models import ARMS
    from .calibration import FAMILIES
    fitted,r = prior("calibrate")
    demo,check = prior("rehearse")
    require(check["parent"] == fitted.as_posix(), "Rehearse current bundle")
    require(not (ROOT/"evaluate.json").exists(), "Earlier test access")
    for k in ("models.py","metrics.py","inputs.py","clocks.py","rotations.py","calibration.py","prepare.py"):
        require(r["code"][k] == code()[k], "Model dependencies changed")
    require(check["code"]["evaluation.py"] == code()["evaluation.py"], "Repeat rehearsal")
    require(sha(fitted/"fitted.pkl") == r["bundle"] and fingerprints() == r["inputs"], "Drift")
    subprocess.run([sys.executable,"-m","unittest","discover","-s","tests"],check=True)
    manifest = dict(date=now(),revision=git("rev-parse","HEAD"),code=code(),config=sha(CONFIG),
                    settings=C, fitted=fitted.as_posix(), receipt=sha(fitted/"run.json"),
                    fitted_metadata=r, arms=ARMS, candidates=FAMILIES,
                    protocol={p:sha(Path(p)) for p in ("docs/protocol.md","docs/selection.md","docs/data.md")},
                    population="Unique eligible observed departures. Matched B assumes realized assignment.",
                    scoring="Brier, AP, capacity, lost-minute MAE, calibration, paired day blocks and slices",
                    failure="Stop on changed hashes, identity, cohort, nonfinite outputs or repeat unlock",
                    access="Prior structural audit, subsequent hashes and schema only. No exploratory March outcomes.")
    LOCK.mkdir()
    save(LOCK/"manifest.json",manifest)
    info["manifest"] = sha(LOCK/"manifest.json")
    print("Freeze",info["manifest"])


def claim(path):
    with path.open("x") as f:
        f.write(now())


def evaluate(folder, info):
    global _ACTIVE
    from .evaluation import score
    clean()
    path = LOCK / "manifest.json"
    require(sha(path) == prior("freeze")[1]["manifest"], "Invalid freeze")
    record = json.loads(path.read_text())
    validate(record,sha(CONFIG),code(),git("rev-parse","HEAD"))
    fitted = Path(record["fitted"])
    r = record["fitted_metadata"]
    require(sha(fitted/"run.json") == record["receipt"] and sha(fitted/"fitted.pkl") == r["bundle"]
            and r["inputs"] == fingerprints() and r["versions"] == info["versions"], "Drift")
    info.update(inputs=r["inputs"],manifest=sha(path), fitted=record["fitted"])
    claim(LOCK/"opened")
    _ACTIVE = object()
    try:
        score(folder,info,fitted,r,release=_ACTIVE)
    finally:
        _ACTIVE = None
    save(LOCK/"scored.json",dict(run=folder.as_posix(),sha=info["predictions"]))
