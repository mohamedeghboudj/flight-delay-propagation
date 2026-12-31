# Week 2 · Forward schedule audit

## Reproduction

From the repository root in Conda base, run the first two commands on a public clone. The last command also needs the [isolated Week 1 inputs and completed receipt](week1.md).

```powershell
conda run -n base python -m unittest discover -s tests -p "test_w2_schedule.py" -v
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode development
```

Each mode creates a fresh ignored run folder. Follow `work/w2_schedule_public.json` or `work/w2_schedule_development.json` to its run. Check the printed run ID, status, Git revision, code hashes and output hashes. A failed attempt leaves the previous successful pointer in place. Public mode audits [the released evidence](../reports/evidence.json). Development mode uses January 1 through February 14, 2025 only. The February reserve and the single-use March evaluation remain closed.

## What changed

At the one-hour decision time we estimate departure risk on the recorded schedule, conditional on observable departures. We also evaluate typical nonnegative minutes. The effective schedule version at that instant is unknown. The three time windows, training purges, learners and seed follow the [original decision](selection.md). Each validation window uses only earlier training rows with both decision and departure plus 15 minutes strictly before the first validation cutoff. No threshold, winner or calibrator is refitted from these results.

The public check builds the full family-by-fold grid, compares sample and event counts and reconstructs the constant, logistic plus ridge, and constrained tree results. It preserves the January 22–31 logistic loss to prevalence despite higher average precision. Equal-weight means give a short and long window the same influence. Pooled Brier and MAE instead average over departures. Average precision is evaluated separately in each fold.

The additional reference groups the training data by reporting carrier and scheduled local four-hour interval. Its probability is the group event count plus 100 times the training prevalence, divided by group size plus 100. It uses the group median for minutes. An unseen group gets both training constants. The grouped training score stays blank to avoid scoring a rate on its own outcomes. A synthetic check caught a fixture with 40% overall prevalence where the example required 20%. A second training group supplies the intended prior.

To isolate station information we replace both airport codes with constants on copies of train and validation and refit the same linear pipeline. Only the probability contrast is interpreted. Distance and elapsed time can still carry route information. Tree versus logistic also changes the learner, so that contrast cannot isolate the value of airport codes.

## Reading the local results

- `forward_scores.json` holds per-fold loss, training gaps, runtime, feature counts, stability and paired differences. Negative differences favor the first model. Inspect both the worst window and sample standard deviation. Training time depends on hardware.
- `station_contrast.json` reports masked minus full Brier. Three- and seven-day moving blocks retain paired rows and some disruption dependence. The first week has only one seven-day block, so its seven-day interval carries no useful uncertainty information. Pooled intervals span multiple refits and exclude selection uncertainty.
- `risk_bins.csv` and `calibration.png` compare mean risk and event frequency in tenths, lower endpoint included, with one included in the last bin. Empty bins have no estimate. Risk minus observed frequency above zero means overprediction. The absolute gap threshold is .02. Average precision and 10% recall declines beyond .01 and .02 respectively are flagged versus the constant. Hourly capacity uses retrospective UTC batches with ceiling rounding. Realized shares accompany the nominal limits.
- `error_slices.csv` reports supported groups of at least 200 flights. Local six-hour bands start at midnight. Route familiarity and origin volume are learned on training only. Volume buckets are unseen, 1–999, 1,000–9,999 and at least 10,000 departures. Compare carriers, weekend indicators and severe support before interpreting errors. A subgroup difference can reflect changing traffic mix.

The original sigmoid failed the separate February check, increasing Brier from .110855 to .143853. That decision stands. The median and absolute-error tree tie at zero in the development reference. Low overall absolute error can coexist with very large misses for delays of at least an hour. A median cannot be interpreted as expected minutes.
