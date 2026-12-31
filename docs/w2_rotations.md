# Week 2 · Rotation audit

## Reproduction

From the repository root in Conda base, run the first two commands on a public clone. The last command also needs the [isolated Week 1 inputs and completed receipt](week1.md).

```powershell
conda run -n base python -m unittest discover -s tests -p "test_w2_rotations.py" -v
conda run -n base --no-capture-output python -m flightdelay.w2_rotations --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_rotations --mode development
```

Each mode creates a fresh ignored run folder. Follow `work/w2_rotations_public.json` or `work/w2_rotations_development.json` to its run. Check the printed run ID, status, Git revision, code hashes and output hashes. A failed attempt leaves the previous successful pointer in place. Public mode audits [the released evidence](../reports/evidence.json). Development mode uses January 1 through February 14, 2025 only. The February reserve and the single-use March evaluation remain closed.

## Which aircraft was knowable?

The primary ledger connects adjacent observed movements under the same tail, carrier and airport continuity rules. The successor must have a positive planned turn up to six hours. The actual assignment and past movement order come from the completed history. Even when the previous arrival was visible, knowing this relationship at T−60 is a hindsight assumption. Reported carrier equality and chronology cannot rule out omitted movements or an aircraft swap.

The audit reconstructs order over the movement ledger before eligibility filtering. Cancellations sit at scheduled departure. Tied times are ambiguous. A running maximum catches an earlier movement still in progress. The predecessor ID must be the immediately preceding leg, used once. A second lookup checks both endpoints, UTC order, carrier, airport, inbound delay, scheduled duration, midnight, short turns and the identity between signed reduction in delay and planned minus actual ground time. These tests also cover candidates accepted only under the twelve-hour sensitivity. Only the original long-gap rejection can be relaxed.

## Selection and recovery

- `coverage.csv` separates matched, omitted and unlinked departures by reporting carrier and reason. A missing predecessor is unobserved. Zero delay cannot be inferred.
- `sensitivity.csv` and `selection.png` vary publication lag within accepted links. Equality at the cutoff is visible. The 0, 5 and 15 minute populations are nested. The separate horizon check varies planned turns over 240, 360 and 720 minutes without changing the matched fit.
- `recovery.csv` splits signed inbound delays at 15. For late inbounds the fraction below 15 on departure is immediate recovery. For the other group it is the fraction remaining below the threshold. Intervals are right-closed. A separate row drops turns shorter than 20 minutes. Mean and median changes use signed minutes, positive for improvement. Ground opportunity includes servicing time and cannot be read as spare capacity.

## Matched comparison

Within the visible sample we split once per forward fold. B0 refits the schedule on that population. B1 adds previous origin, previous scheduled duration and planned ground opportunity. B2 adds previous arrival deviation. All arms use the same logistic and ridge specifications, row order and train-only preprocessing. Only their feature lists change.

`matched_scores.csv` contains training and forward losses, gaps, feature counts, ranking, calibration and duration diagnostics. In `contrasts.json` subtract the second arm's loss from the first flight by flight. Negative favors the first. The public summary compares equally weighted and size-weighted folds. The latter must match pooled differences on the private `matched.parquet`. Early January provides training history. The 190,806 evaluated rows therefore differ from the 266,783 matched development rows.

The recovery and paired loss intervals use 1,000 resamples of contiguous three- and seven-day blocks with seed 42. The day is the successor's local service date. These are approximate intervals conditional on the observed cohort. They preserve some temporal dependence but cannot account for all dependence among aircraft, airports, weather and overlapping training windows. Do not extend the conditional result to flights whose previous arrival was still unknown.
