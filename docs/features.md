# Feature and population contract

| Task | Predictors and source | Unit and availability assumption | Failure and check |
|---|---|---|---|
| A and B0 | Reporting_Airline, Origin, Dest | Categories known from the local schedule at T−60 | New levels use zero indicators. Test on an unseen station. Tree excludes station codes. |
| A and B0 | FlightDate, CRSDepTime | Local weekday and sine/cosine of minutes since midnight, recorded plan | Invalid clock, DST gap or fold blocks UTC scheduling. Test rollover and folds. |
| A and B0 | CRSElapsedTime, Distance | Scheduled minutes and miles at T−60 | Training median imputation. No actual duration. Perturb outcome fields. |
| B1 additions | Previous origin, scheduled elapsed and scheduled ground opportunity | Code and minutes assuming the actual pairing known at T−60 | Adjacency is retrospective. Test airport, carrier, cancellation, tail, tie and timing. |
| B2 addition | Previous ArrDelay | Signed minutes. Prior gate arrival + 5 minutes ≤ decision | Withhold unavailable rows in all paired arms. Test both sides of cutoff. |

No serialized source data enter features. Actual gate and wheel times, status, outcomes, cause minutes and subsequent schedules are forbidden in A. The five-minute reporting and fifteen-minute training-label lags simulate internal operational access. Public monthly releases were not contemporaneous. Time keys use UTC minutes relative to Jan 1, retaining local clocks as text. The service date governs splits. Day boundaries can overlap in UTC.

## Row and linkage policy

Read strict UTF-8 comma records with CSV quoting. Validate the 109 named fields, trailing empty field and numeric partition. The physical source SHA and within-month ordinal identify an observation. The integer ID encodes month and ordinal within that input manifest. The business key uses date, reporting carrier, flight number, endpoint IDs and scheduled departure. Keep the first exact copy and exclude all conflicting versions. Reconcile in order through missing keys, contradictory status, cancellation, unresolved time, missing or inconsistent labels, gate conflict and already-departed cases. Diverted flights with credible departures remain eligible.

Use the original clock for local schedule harmonics. Interpret 2400 as next midnight and 0000 as start of day. Verify arrival at the destination against scheduled elapsed time. Only if elapsed is missing, allow a unique candidate in the following 20 hours. Compare actual departures against signed deviations and actual arrivals independently against both signed deviations and elapsed time. Ambiguous mapping is unresolved. PBI was missing in the development reference. Do not substitute nearby airports.

The movement ledger uses actual gate departure with scheduled barriers for canceled or untimed operations. Treat unresolved tail order on the current or previous service date conservatively. Refuse to bridge negative or zero scheduled opportunities, overlapping, swapped, unresolved, diverted or gate-return movements. Check only immediate observed neighbors, carrying four days of earlier history into final scoring. Outside-network legs and unrecorded changes remain possible. Recovery means a next departure below 15 minutes following an arrival at least 15 minutes late. Endpoints without a usable successor are censored. Ground time includes servicing.

## Sources and limits

See the [data card](data.md). The local README defines signed and nonnegative fields separately. Its compact date example differs from the observed hyphenated format. The 2025 directive specifies the tail after wheels-off subject to diversion rules, allows predominant cause accounting, and discusses swaps. Count observed cause minutes on ordinary arrivals ≥15 minutes late. Keep partial and absent fields separate. Cancellation codes have their own population. These fields cannot establish the initiating disruption.
