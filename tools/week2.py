"""Verify a complete Week 2 run set and extract only named aggregate results."""
import json
from pathlib import Path

import pandas as pd

from flightdelay.core import code, prior, require, run, save, sha
from flightdelay.week1 import inputs

EVIDENCE = Path("reports/evidence.json")
MODULES = ("schedule", "rotations", "causes")


def verify_run(folder, receipt, revision, source, parent=None):
    require(receipt["commit"] == revision and receipt["code"] == source, "Mixed code snapshots")
    if parent is not None:
        require(receipt["parent"] == parent[0].name and receipt["inputs"] == parent[1]["inputs"],
                "Mixed development parents")
    require(receipt["files"] and all(sha(folder / name) == digest
            for name, digest in receipt["files"].items()), "Changed run product")


def read_json(path):
    return json.loads(path.read_text(encoding="utf8"))


def records(folder, name, columns):
    frame = pd.read_csv(folder / name)
    return json.loads(frame[columns.split()].to_json(orient="records", double_precision=12))


def collect(folder, info):
    parent = prior("week1")
    current = code()
    revision = parent[1]["commit"]
    verify_run(*parent, revision, current)
    require(parent[1]["inputs"] == inputs(), "Development sources changed")
    digest = sha(EVIDENCE)
    require(parent[1]["evidence"] == digest, "Stale reference")
    info.update(parent=parent[0].name, inputs=parent[1]["inputs"], evidence_digest=digest,
                verifier=sha(Path(__file__)), analysis_revision=revision)
    stages = {"week1": parent[0]}
    modules = {}
    for key in MODULES:
        for mode in ("public", "development"):
            stage = f"w2_{key}_{mode}"
            path, receipt = prior(stage)
            require(receipt["stage"] == stage and receipt["mode"] == mode and
                    receipt["evidence_digest"] == digest, "Wrong stage or evidence")
            verify_run(path, receipt, revision, current, parent if mode == "development" else None)
            stages[stage] = path
        require(sha(path / "summary.json") == sha(stages[f"w2_{key}_public"] / "summary.json"),
                "Public and development summaries disagree")
        modules[key] = path
    info["receipts"] = {path.name: sha(path / "run.json") for path in stages.values()}
    a, b, c = [modules[k] for k in MODULES]
    a_scores = read_json(a / "forward_scores.json")
    b_scores = records(b, "matched_scores.csv", "lo hi arm features seconds train_n train_events "
                       "train_brier train_mae gap_brier gap_mae gap_risk n events prevalence risk brier "
                       "mae ap median_error rmse bias zero severe severe_mae")
    # Explicit aggregate fields only. No run paths or individual flight keys.
    output = dict(revision=revision, reference_sha256=digest,
                  runs={stage: path.name for stage, path in stages.items()},
                  schedule=a_scores, stations=read_json(a / "station_contrast.json"),
                  rotations=dict(scores=b_scores, paired=read_json(b / "contrasts.json"),
                                 coverage=records(b, "sensitivity.csv", "kind minutes included n events risk"),
                                 recovery=records(b, "recovery.csv", "band late n events below fraction "
                                                  "change_mean change_median low3 high3 low7 high7")),
                  causes=read_json(c / "summary.json"))
    output["causes"].pop("pending")
    output["causes"].update(balance=read_json(c / "completeness.json"),
                            population=records(c, "population.csv", "bucket n any_component"),
                            departure_arrival=pd.read_csv(c / "departure_arrival.csv", index_col=0).values.tolist(),
                            cooccurrence=pd.read_csv(c / "cooccurrence.csv", index_col=0).values.tolist())
    groups = pd.read_csv(c / "groups.csv")
    supported = groups[groups.supported & groups.field.eq("LateAircraftDelay")]
    output["causes"]["ranges"] = supported.groupby("axis").flight_share.agg(["size", "min", "max"]).to_dict("index")
    output["causes"]["hours"] = supported[supported.axis == "hour"][
        ["label", "complete", "flights", "flight_share", "minute_share"]].to_dict("records")
    slices = pd.read_csv(a / "error_slices.csv")
    slices = slices[(slices.model == "tree") & (slices.axis != "carrier")]
    output["schedule"]["tree_slices"] = slices.to_dict("records")
    require(sum(r["valid_n"] for r in a_scores["folds"] if r["model"] == "constant") == 524065,
            "Schedule total")
    require(sum(r["n"] for r in b_scores if r["arm"] == "B2") == 190806, "Matched total")
    require(sum(map(sum, output["causes"]["matrix"])) == 94601, "Linked arrival total")
    save(folder / "week2.json", output)
    info["files"] = {"week2.json": sha(folder / "week2.json")}
    print("Verified seven completed runs at", revision)


if __name__ == "__main__":
    run("week2", collect)
