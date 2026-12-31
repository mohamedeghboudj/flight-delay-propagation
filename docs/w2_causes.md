# Week 2 · Ordinary late-arrival reports

## Reproduction

From the repository root in Conda base, run the first two commands on a public clone. The last command also needs the [isolated Week 1 inputs and completed receipt](week1.md).

```powershell
conda run -n base python -m unittest discover -s tests -p "test_w2_causes.py" -v
conda run -n base --no-capture-output python -m flightdelay.w2_causes --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_causes --mode development
```

Each mode creates a fresh ignored run folder. Follow `work/w2_causes_public.json` or `work/w2_causes_development.json` to its run. Check the printed run ID, status, Git revision, code hashes and output hashes. A failed attempt leaves the previous successful pointer in place. Public mode audits [the released evidence](../reports/evidence.json). Development mode uses January 1 through February 14, 2025 only. The February reserve and the single-use March evaluation remain closed.

## Which arrivals have an ordinary report?

The [2025 BTS Technical Directive 39](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-39-technical-directive-reporting-time) describes separate cancellation codes, the 15-minute arrival boundary, predominant-cause reporting and the swap exception for late aircraft. The five fields in the [reporting carrier table](https://transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ) describe assigned minutes. These are retrospective outcomes and are never forecast inputs.

Start with scheduled records, exclude the union of duplicate copies, conflicting keys and invalid statuses, and count every remaining row once. Canceled and diverted movements are separate. For other arrivals separate missing deviations, below 15 and at least 15. Departure delay cannot place a flight in the last bucket. Compare `population.csv`, `cancellations.csv` and `departure_arrival.csv`. The receipt also counts missing measurements.

## What balances?

Count observed fields before summation. All absent, partial, five recorded zeros and five observed components with a positive total have different meanings. Require all five fields for the sum. Check nonfinite, fractional, negative and excessive assignments. Compute arrival deviation minus the reported sum on each row. A test constructs opposite residuals with a perfectly balanced grand total to ensure both fail. Keep `completeness.json`, `nulls.csv` and `residuals.csv` even when reconciliation blocks further interpretation.

On reconciled rows each positive category earns one flight count. Minutes are added once to each respective component. `patterns.csv` preserves joint patterns and `cooccurrence.csv` gives a symmetric matrix with marginal counts on its diagonal. `components.csv` separates the share of complete flights from the share of all attributed minutes. `groups.csv` uses the same rule for reporting carrier, destination and scheduled local departure hour. Suppress percentages below 200 complete arrivals per group. Differences may reflect schedule mix, severity or reporting practice.

## What disagrees?

The comparator uses ordinary late arrivals with accepted observed predecessors, known inbound delay and nonmissing late-aircraft minutes. It does not require visibility at T−60. The public evidence stores attribution first. `linked.csv` displays previous arrival at least 15 minutes late on rows and positive late-aircraft minutes on columns. The asymmetric off-diagonals catch accidental transposition. Unknown exposure is excluded explicitly.

Both modes render `cause_shares.png` and `inbound_attribution.png`. The first shows how a category can appear often but absorb a smaller share of minutes. The second reports counts and percentages within each observed inbound class. An aircraft can recover, be swapped, face a short turn or receive a different attributed cause. These records cannot distinguish all such mechanisms. Recorded weather minutes do not measure all disruption related to weather.

## Independent controls

The public audit checks all 45 development dates, the signed delay histogram, linked and unlinked group totals, the departure event boundary, validation family keys and the sum of service-day counts in each A validation window. These departure checks are independent of the arrival denominator. The development pass separately checks each reported balance and all four linked counts against the approved reference.
