# Week 1 verification

**Scope** — Reproduce the development pilot, including its failures, from the original January and February 2025 ZIPs and the airport reference. The released evaluation has already used March. This command never requests a March path, changes a frozen receipt or fits a calibrator.

## Two ways to check the work

From the repository root, compare `conda info --base` with `conda run -n base python -c "import sys; print(sys.prefix)"`. Run the following in order, stopping on a nonzero exit.

```powershell
conda run -n base python -m unittest discover -s tests
conda run -n base python tools/notebook.py
```

These use fictional fixtures and public aggregates. The fresh base kernel writes only the local executed notebook. For a real replication, supply the first two monthly ZIPs and airport table in the [data contract](data.md). Run in a clean clone with the tested dependencies. A run may take several minutes.

```powershell
conda run -n base --no-capture-output python -m flightdelay.week1
```

A complete run creates a fresh directory under `work/runs/` and publishes only its local pointer `work/week1.json`. On failure the previous successful pointer remains valid for its original configuration. Verify status and source hashes before use. New code can import `development(columns, links=False)` from `flightdelay.week1`. It checks dependency, input, configuration and partition digests, includes rid and day, optionally left joins verified pair metadata, and applies **no eligibility filter**. Read only necessary fields. Keep every row and derivative local.

## Acceptance by day

| Day | Evidence to inspect | Failure condition |
|---|---|---|
| 1 | [Setup](reproduction.md), tests, clean notebook, sample recorded in the original launch log | Missing base, private paths tracked, invalid headers or no real input verification |
| 2 | `waterfall1.parquet`, `waterfall2.parquet`, `run.json` | Any unexplained row, duplicate eligible key, imputed or contradictory target |
| 3 | `clocks1.csv`, `clocks2.csv`, separate `events1.parquet` and `events2.parquet`, tests for missing zones, rollover, DST, availability | Outcome-dependent schedule, future label, joined row multiplication |
| 4 | [Feature contract](features.md), [selection](selection.md), notebook development chart, local missingness and daily tables | Reserved dates enter exploration or labels enter the model matrix |
| 5 | `coverage.csv`, `pairs.parquet`, link reasons, arithmetic and availability tests | Ambiguous neighbors accepted, broken turn identity or counts differ from the published evidence |
| 6 | Three local forward files and the table below | Forward sample sizes or reference and linear losses fail to reproduce |
| 7 | New directory, source hashes, receipt, negative controls and clean test run | Failed assertion, stale inputs, nonfinite prediction or mismatched evidence |

## Forward validation

These figures come from the [published development folds](selection.md) and the repository's `reports/evidence.json`. Train only where both decision and actual departure plus 15 minutes precede the first validation decision. Service days 1–45 cover January 1 through February 14. Losses are on the later block. Brier measures squared probability error. MAE measures minutes.

| Later block | Training rows after purge | Validation rows | Late departures | Prevalence Brier | Logistic Brier | Median MAE | Ridge MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Jan 15–21 | 229,414 | 115,628 | 18,756 | .140721 | .138507 | 11.932 | 22.123 |
| Jan 22–31 | 345,629 | 168,507 | 22,042 | .119302 | .120950 | 9.736 | 19.423 |
| Feb 1–14 | 512,359 | 239,930 | 44,028 | .149835 | .148831 | 14.151 | 21.118 |

The second fold illustrates how a trained probability model can lose to prevalence. Ridge lost to the zero median on all three blocks. The denominator excludes cancellations and unresolved departures. Severe observations remain in the losses. A low median loss does not imply useful forecasts for severe events.

## Data and rotation checks

January retained 520,546 of 539,747 rows. Early February retained 239,930 of 244,533. The combined exclusions were 19,616 cancellations and 4,188 unresolved scheduled departures. PBI was absent from the usable airport mapping. A missing destination zone can prevent linkage even when the departure remains usable. Overlapping quality flags must never be subtracted again.

The ledger retains 521,450 adjacent pairs among 760,476 eligible departures. The primary rule bounds planned ground opportunity at six hours and excludes disrupted or uncertain movements from conventional pairs. Inbound visibility further restricts this to 266,783. The published study describes the resulting selection effect. The operating tail and movement order are hindsight information. The observed links cannot establish what dispatchers knew at T−60.

The original local inspection covered 37 accepted and rejected examples including ties, overnight movements, exceptionally late operations, short turns and a month boundary. This was an agent review with arithmetic checks. Independent human verification remains valuable. The local coverage table gives counts and late events by carrier, reason and matched status. Row-level examples stay private.

## What the checks establish

The isolated runner validates both monthly file structures, discards the reserved February rows before normalization, keeps development days only and rebuilds each output. The ZIP stream necessarily passes through the full February file. The runner never uses the reserved outcomes in analysis. It compares validation counts exactly and Brier and MAE within absolute tolerance 0.000001. A source version difference requires diagnosis. Do not relax tolerances to obtain a pass. The original training, calibration, freeze and evaluation pointers remain undisturbed.
