# Week 2 findings · What could we know an hour before departure?

**The biggest difference was which flights we could see.** Of 521,450 accepted aircraft links, the five-minute reporting assumption made 266,783 usable at the forecast cutoff. Late departures were over four times as common in the remaining links. The measured improvement from knowing an inbound delay applies only to that selected sample.

This is a development audit of US reporting-carrier data from January 1 through February 14, 2025. The [original study](study.md) already evaluated its frozen choices once. These checks preserve the February calibration decision and the March test. They do not provide another independent test, evidence of operational savings or a forecast for another airline.

| Question | Population | Main evidence |
|---|---|---|
| Can schedules identify risk? | 760,476 eligible departures, 524,065 scored out of time | A simple carrier and time reference was competitive with the tree. Calibration changed sharply over time. |
| Does a late aircraft recover? | 88,051 late arrivals with an accepted next departure | 29,005 recovered immediately. More planned ground time coincided with more recovery. |
| Does knowing its arrival help? | 190,806 forward forecasts with an observable predecessor | The probability gain was consistent but small. Average absolute minute error fell by about four seconds. |
| What did carriers report? | 146,807 ordinary late arrivals | All five components reconciled. Almost half the flights had multiple positive components. |

## 1. Schedule forecasts

We predicted whether departure would be at least 15 minutes late and separately estimated nonnegative delay minutes. A forecast is conditional on a recorded schedule and evaluable departure. Of 784,280 scheduled rows, 19,616 cancellations and 4,188 unresolved scheduled departures were excluded. We trained on earlier days only, requiring every training outcome plus 15 minutes to precede the earliest validation decision. The three validation windows held 115,628, 168,507 and 239,930 departures. Their event rates were 16.22%, 13.08% and 18.35%.

### Model comparison

Lower Brier is better. The mean gives each validation period equal weight. The grouped reference uses training carrier and four-hour local time blocks with 100 prior observations of smoothing. The masked fit replaces the origin and destination codes with constants in both training and validation. It retains duration and distance, which can still identify routes indirectly.

| Forecast | Jan 15–21 | Jan 22–31 | Feb 1–14 | Mean | SD | Fit seconds, total |
|---|---:|---:|---:|---:|---:|---:|
| Prevalence | 0.140721 | 0.119302 | 0.149835 | 0.136619 | 0.015674 | 0.02 |
| Logistic | 0.138507 | 0.120950 | 0.148831 | 0.136096 | 0.014096 | 10.07 |
| Tree | 0.137031 | 0.119302 | 0.147320 | 0.134551 | 0.014172 | 9.33 |
| Carrier and time | 0.138098 | 0.119227 | 0.146116 | 0.134480 | 0.013805 | 0.11 |
| Masked logistic | 0.138181 | 0.120651 | 0.148497 | 0.135776 | 0.014078 | 3.64 |

The worst Brier window for each candidate was February 1–14. The fold standard deviation (SD) is descriptive. The tree and constant look tied in the second window after rounding. The unrounded difference is under 0.000001. Tree validation minus training Brier moved from −0.03189 and −0.03680 in January to +0.00369 in February. The large negative January gaps coincide with a lower event rate than in training. They do not by themselves establish better generalization. The tree used 25 encoded features versus 682 for logistic. Fit seconds include the paired duration model where applicable.

The grouped probability beat training prevalence in all three windows. It also beat the tree in the last two. The pooled tree minus grouped Brier difference was **+0.000340** with a three-day block interval of −0.001520 to +0.002745 and a seven-day interval of −0.001014 to +0.002194. The evidence does not establish a reliable advantage for either. The frozen tree remains the historical choice.

Masking airport codes slightly lowered logistic Brier in each window. Pooled masked minus full was **−0.000321** with intervals of −0.000943 to +0.000263 and −0.000948 to +0.000251. Station-level estimates may be noisy or shift between periods. We cannot conclude that airports lack predictive information. The full model also ranked better by average precision in every window than the masked fit.

### Ranking, calibration and errors

| Forecast | Jan 15–21 AP / recall | Jan 22–31 AP / recall | Feb 1–14 AP / recall |
|---|---:|---:|---:|
| Prevalence | 0.1622 / 10.00% | 0.1308 / 11.75% | 0.1835 / 9.02% |
| Logistic | 0.2316 / 13.39% | 0.1622 / 13.43% | 0.2261 / 13.32% |
| Tree | 0.2204 / 13.22% | 0.1538 / 12.20% | 0.2232 / 12.70% |
| Carrier and time | 0.2230 / 14.09% | 0.1617 / 12.42% | 0.2446 / 13.19% |
| Masked logistic | 0.2185 / 13.55% | 0.1524 / 12.36% | 0.2209 / 13.51% |

Average precision (AP) and recall at nominal 10% capacity tell a different story from calibration. The realized review shares were 10.073%, 10.067% and 10.065%. No candidate crossed the prescribed AP or recall deterioration thresholds against the constant. The January 22–31 logistic model ranked events better yet had worse Brier than the constant.

Average precision evaluates event ranking. Recall at 10% uses the highest risks within each UTC decision hour, rounding the number of slots up. It is retrospective because a decision at the start of an hour cannot see later forecasts. Ties in a constant forecast use a stable source ordinal. The nominal capacity does not guarantee a fixed real-time workload.

![Forward calibration with nonempty risk bins and logarithmic counts](week2-calibration.png)

In January the tree overstated event rates by 6.93 and 6.91 percentage points. The constant and grouped probabilities also exceeded the two-point warning threshold. The errors were larger in the afternoon or evening. For January 22–31 the tree gap reached 8.89 points across 34,410 flights scheduled from 18:00 to midnight. In early February its overall gap was close to zero, yet it still understated evening risk by 1.82 points across 49,445 departures. Sparse high-risk bins are especially uncertain. The published sigmoid calibration failed its reserved February check, so we retained the original decision. We did not fit a new calibrator or threshold.

The February average also hid opposite weekday and weekend errors. The tree understated risk by 2.11 points across 174,986 weekday flights and overstated it by 5.58 points across 64,944 weekend flights. Across origin groups with 1–999, 1,000–9,999 and at least 10,000 training departures the corresponding gaps were −1.41, +1.63 and −1.49 points. Only 138 February validation flights were on routes unseen in training. We withheld that slice under the 200-flight reporting rule.

| Absolute minute error | Jan 15–21 | Jan 22–31 | Feb 1–14 |
|---|---:|---:|---:|
| Training median and absolute-loss tree | 11.932 | 9.736 | 14.151 |
| Group median | 12.011 | 9.804 | 14.152 |
| Ridge, clipped at zero | 22.123 | 19.423 | 21.118 |
| Median on actual delays ≥60 minutes | 145.55 | 144.19 | 145.90 |
| Ridge on actual delays ≥60 minutes | 123.02 | 126.93 | 129.80 |

The zero median minimizes typical loss here but badly misses long delays. Ridge reduced errors among severe outcomes and performed worse overall. This subset is defined by the future outcome and cannot be used to choose a different forecast in advance. A median estimate is not an expected delay.

See [schedule methods and failure checks](../docs/w2_schedule.md) for definitions, event maturity, subgroup support and the controlled contrast.

## 2. Aircraft continuity, recovery and selection

A link requires the same recorded aircraft and carrier, airport continuity, usable adjacent movements, chronological consistency and a positive scheduled turn no longer than six hours. The independent audit reconstructed immediate neighbors on the full movement history and checked both endpoints, overlapping activity and ground-time arithmetic. It found 16,120 links crossing service dates and 2,558 planned turns shorter than 20 minutes. An end of observation is censoring. Missing links never count as recovery.

### How often was the next departure below 15 minutes late?

Among late inbounds, **32.94%** recovered immediately and 59,046 remained late. The approximate three-day interval was 30.14–37.03%, and the seven-day interval was 30.76–38.14%. Excluding short turns moved the estimate to 33.06%. Among 433,399 inbounds below the threshold, 91.84% stayed below it at departure.

| Planned minutes | Late inbounds | Recovered | Recovery, 3-day interval | Mean / median reduction in signed delay | Stayed below 15 after an inbound below 15 |
|---|---:|---:|---:|---:|---:|
| 1–45 | 23,030 | 2,716 | 11.79% (10.21–14.32%) | −4.26 / 1 min | 90.44% |
| 46–90 | 47,826 | 14,392 | 30.09% (26.74–34.34%) | 5.46 / 9 min | 92.56% |
| 91–180 | 11,170 | 7,337 | 65.68% (62.14–70.31%) | 38.77 / 37 min | 92.17% |
| 181–360 | 6,025 | 4,560 | 75.68% (73.03–78.74%) | 80.70 / 61 min | 90.14% |

Reduction equals previous signed arrival delay minus successor signed departure delay. It also equals planned minus actual ground time. The shortest turns had a positive median reduction but a negative mean, consistent with some large increases in delay. Ground time includes essential servicing. Route, airport, inbound severity and disruption conditions can differ across bands. This comparison cannot estimate what adding scheduled minutes would accomplish.

### What the availability rule removes

![Visible and omitted departure risk at three reporting lags](week2-selection.png)

| Reporting lag | Visible links | Visible late rate | Omitted links | Omitted late rate |
|---|---:|---:|---:|---:|
| 0 min | 306,117 | 6.84% | 215,333 | 34.12% |
| 5 min | 266,783 | 6.85% | 254,667 | 29.90% |
| 15 min | 192,582 | 7.04% | 328,868 | 24.59% |

At five minutes, the previous gate arrival plus five minutes must be no later than scheduled departure minus one hour. Only 35.08% of eligible departures qualify. The 239,026 departures with no accepted link are separate from the omitted group. Extending the planned turn limit from four to six to twelve hours gives 507,978, 521,450 and 640,726 eligible links. Longer gaps increase the opportunity for an unobserved movement. We kept the primary six-hour definition.

### How much does the previous arrival add?

B0 refits schedule features on the matched population. B1 adds planned prior origin, duration and ground opportunity. B2 adds observed signed arrival delay. The actual aircraft assignment and immediate predecessor are known retrospectively. There is no timestamped assignment snapshot at the forecast cutoff. We cannot assume a dispatcher would know the same pairing.

| Window | Flights | B0 Brier / MAE | B1 Brier / MAE | B2 Brier / MAE |
|---|---:|---:|---:|---:|
| Jan 15–21 | 41,471 | 0.058158 / 7.251 | 0.057919 / 7.196 | 0.057737 / 7.110 |
| Jan 22–31 | 65,244 | 0.048795 / 6.235 | 0.048610 / 6.132 | 0.048482 / 6.054 |
| Feb 1–14 | 84,091 | 0.064720 / 7.111 | 0.064519 / 7.049 | 0.064355 / 7.009 |

| Paired difference | Brier | 3-day interval | MAE in minutes | 3-day interval |
|---|---:|---:|---:|---:|
| B2 minus B1 | −0.000156 | −0.000228 to −0.000087 | −0.0631 | −0.0964 to −0.0319 |
| B1 minus B0 | −0.000204 | −0.000287 to −0.000137 | −0.0744 | −0.1156 to −0.0461 |
| B2 minus B0 | −0.000360 | −0.000495 to −0.000253 | −0.1375 | −0.2106 to −0.0807 |

B2 improved on B1 in all three development windows. Seven-day intervals for that contrast were −0.000185 to −0.000096 Brier and −0.0930 to −0.0413 minutes. The improvement is small even where the direction is stable. B2 also overpredicted by 2.49 and 2.19 percentage points in the January windows. In the already released March study the minute difference was close to zero. No forecast gain represents minutes saved by an intervention.

See [rotation methods](../docs/w2_rotations.md) for time checks and interpretation.

## 3. Reported causes and observed history

The [BTS directive for 2025](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-39-technical-directive-reporting-time) separates cancellation codes from ordinary late-arrival attribution. It also permits predominant-cause reporting under specified conditions and describes an aircraft-swap exception. We excluded 19,616 cancellations and 1,647 diversions from ordinary reports. Another 616,210 arrivals were below 15 minutes. No ordinary arrival lacked its deviation.

Using departure lateness instead would have missed 37,824 qualifying reports and included 30,268 departures whose arrivals were below 15. **All 146,807 qualifying arrivals** had five observed components, no negative or fractional minutes, and an exact row-level balance. The components sum to 10,346,930 minutes. No discrepancy was hidden by offsetting residuals.

![Positive flight shares compared with attributed minute shares for five categories](week2-causes.png)

The National Airspace System category appeared most often, but carrier and late-aircraft assignments accounted for the most minutes. Of the reports, 70,661 (48.13%) had several positive causes. Carrier and national airspace minutes co-occurred on 30,056 flights and carrier and late-aircraft minutes on 29,262. Flight shares overlap. Only the minute shares form a partition. The weather category cannot measure all disruption influenced by weather.

Among groups with at least 200 complete late arrivals, the share with positive late-aircraft minutes ranged from 22.92% to 61.41% across 14 carriers and from 16.84% to 63.81% across 112 destinations. There were 19 supported scheduled departure hours. At 06:00 local time, 284 of 6,390 reports included late-aircraft minutes (4.44%). At 18:00 the figure was 6,062 of 10,886 (55.69%). These are percentages among qualifying late arrivals, sensitive to traffic mix and reporting practices. They do not measure the probability of becoming late.

![Observed inbound lateness against positive late-aircraft attribution, conditional on each inbound class](week2-inbound.png)

The comparison uses 94,601 ordinary late arrivals with observed links. Another 52,206 had no accepted predecessor. Neither the schedule eligibility filter nor the five-minute forecast filter belongs here. **17,379 cases (18.37%) disagreed** under the chosen binary definitions.

- In 7,616 cases the observed inbound was below 15 but the carrier recorded late-aircraft minutes. A short turn, a smaller incoming delay or a swap could contribute.
- In 9,763 cases the inbound was at least 15 minutes late but the report assigned no late-aircraft minutes. Recovery or a different attributed cause could explain this.

The two indicators answer different questions. Neither is a ground-truth label for the other. See [reporting methods](../docs/w2_causes.md).

## 4. Reproducibility and scope

The clean run used analysis commit `a111806` on December 31, 2026. All three modules used the same fresh Week 1 run, `20261231T155902465679-week1`. Against the separate module runs, all 31 development products agreed byte for byte except the two score files containing fit times. Every non-timing field in those two files agreed. The integration check recorded the seven run receipts locally under `20261231T160135565526-week2`. The frozen pilot configuration and public evidence were unchanged.

The [aggregate scorecards](week2.json) identify the seven source runs and the analysis revision. They include per-window training and validation losses, calibration, capacity, fit times, features, severe errors, slice support, contrast intervals, reporting checks and the co-occurrence matrix in the figure's category order. Exact fit times vary by machine. Individual forecasts, movements, trained objects and full receipts stay local.

The interval estimates resample contiguous service-day blocks with replacement, keeping each comparison paired within the same rows. We used seed 42 and 1,000 replicates for each block length. Reported intervals use the 2.5th and 97.5th percentiles. Three windows and 31 forward service days limit precision. These intervals cannot capture every source of temporal dependence or uncertainty from model choice. We did not add optional clustering, live deployment or additional model searches.

Run the following in order from the repository root on a clean checkout in Conda base. The public commands work without airline data. The remaining commands require the [Week 1 inputs](../docs/week1.md). Stop at the first nonzero exit. For a new set of matching receipts run all commands on a single revision.

```powershell
conda run -n base python -m unittest discover -s tests
conda run -n base python tools/review.py
conda run -n base python tools/notebook.py
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_rotations --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_causes --mode public
conda run -n base --no-capture-output python -m flightdelay.week1
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode development
conda run -n base --no-capture-output python -m flightdelay.w2_rotations --mode development
conda run -n base --no-capture-output python -m flightdelay.w2_causes --mode development
conda run -n base python -m tools.week2
```

The verifier checks the parent, configuration, source and output hashes, revision and public summaries before writing a local aggregate file. Follow the printed run directory or `work/week2.json`. Compare counts exactly and reference Brier and MAE within 0.000001 absolute tolerance. A mixed revision, changed input or failed check blocks acceptance. The historical protocol, selection, evidence and single-use evaluation remain unchanged.
