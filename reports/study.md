# Can a late aircraft recover by its next departure?

**March 2025 · US reporting carriers · historical experiment**

Of 70,578 linked arrivals at least 15 minutes late, **21,402 recovered by the next departure (30.32%)**. When a previous arrival was already observable at forecast time, its delay added a small probability improvement. The same information gave no clear improvement in minute error.

[Aggregate evidence](evidence.json) · [Operations brief](operations.md) · [Model card](model-card.md)

## 1. The monitoring decision

An operations coordinator could rank scheduled flights for attention one hour before gate departure. Study A estimates departure risk using the recorded plan. The label is a gate departure at least 15 minutes behind schedule. The magnitude target is signed departure delay floored at zero. Study B retrospectively assumes the operating tail and predecessor were known. The historical files cannot verify that assumption or recreate an actual dispatcher's queue.

## 2. Who entered the analysis?

| Service dates | Scheduled rows | Canceled | Invalid scheduled departure | Other gate exclusion | Eligible |
|---|---:|---:|---:|---:|---:|
| Jan 1–31 | 539,747 | 16,312 | 2,889 | 0 | 520,546 |
| Feb 1–14 | 244,533 | 3,304 | 1,299 | 0 | 239,930 |
| March | 600,872 | 6,923 | 3,395 | 1 | 590,553 |

Feb 15–28 was reserved for calibration (254,746 eligible of 260,351). Study A includes valid departures that later diverted. The pilot found no duplicate-key conflicts or disagreements among observed departure labels. PBI lacked a usable airport mapping in development, making this a geographically selective sample. Quarantining return, diversion and timing conflicts for rotations leaves 581,642 conventional March legs before adjacency checks. The ledger retains barriers, including cancellations where a tail was available. Missing movements remain possible.

Development had 94,655 late departures in January and 44,028 in early February (18.18% and 18.35%). The 99th percentile of signed delay was 203 and 201 minutes respectively. Low overall movement between periods hides sharp daily changes.

![Development distributions, service-day volume, linkage and recovery](development.png)

The daily line uses the right axis. Bars use the left. Early departures explain the zero-minute median. Long gaps account for most unmatched observations. Longer turns coincide with higher recovery, but scheduled ground time includes servicing and does not measure discretionary slack.

## 3. Schedule forecast

Final models used 750,915 departures through Feb 14 after enforcing a 15-minute label lag before the earliest reserve decision. Target prevalence in March was **112,866 / 590,553 (19.11%)**. Brier is mean squared probability error, so lower is better. AP is average precision, with prevalence as the uninformative ranking reference.

| March model | Brier | AP | Minute MAE | RMSE | Severe MAE |
|---|---:|---:|---:|---:|---:|
| Training prevalence and median | .154720 | .1911 | 14.872 | 54.214 | 145.26 |
| Carrier and four-hour group | .149418 | .2673 | 14.871 | 54.205 | 145.22 |
| Logistic and clipped ridge | .148486 | .2798 | 21.144 | 51.811 | 128.55 |
| **Frozen tree and median** | **.148947** | **.2765** | **14.872** | **54.214** | **145.26** |

The tree improved Brier over constant by .005773 (paired 95% interval for tree minus constant −.007799 to −.003676). Its advantage over the grouped forecast was uncertain (−.001116 to +.000254). Logistic regression narrowly beat the selected tree in March. We kept the earlier selection. The simple median predicted zero every time, giving median absolute error zero, mean signed error −14.87 minutes and poor forecasts for 41,398 departures delayed at least an hour. The boosted median tied zero in all development folds. A typical delay of zero says little about the costliest disruptions.

The tree predicted 18.13% risk on average. A sigmoid fitted on Feb 15–21 worsened Feb 22–28 Brier from .110855 to .143853, so the raw model was retained. The reliability chart shows underprediction in the two higher occupied bins. Only 3,212 forecasts fell in the highest occupied bin.

![Reliability and sample sizes by risk bin](reliability.png)

At a sequential threshold of .242076 fixed on Feb 22–28, 60,168 departures were flagged (10.19%). There were 17,929 true positives, 42,239 false alarms, 94,937 misses and 435,448 true negatives. Precision was 29.80%, recall 15.89%.

| Retrospective hourly capacity | Precision | Recall |
|---|---:|---:|
| 5% | 25.17% | 6.67% |
| 10% | 24.51% | 12.90% |
| 20% | 23.79% | 24.96% |

These comparisons take the ceiling in each UTC decision hour, breaking ties by source ordinal. File ordering can correlate with schedule, particularly for tied constant scores. Hourly ranking sees the entire batch. The threshold applies one forecast at a time and may concentrate alerts in busy periods.

## 4. Does prior arrival information help?

Of 421,754 linked March departures, 201,683 met the assumed five-minute publication lag by T−60. This is **34.15% of eligible departures**. In the timed sample, 13,845 were late (6.86%). Of 220,071 omitted links, 65,087 were late (29.58%). Excluding airborne or recently arrived aircraft removes many disruptions.

Each arm was refitted on the same 263,890 matched historical rows. All use logistic regression and clipped ridge, with the same category and regularization policies.

| Matched arm | Brier | AP | Recall at 10% | Minute MAE |
|---|---:|---:|---:|---:|
| B0 schedule | .063496 | .0957 | 15.47% | 7.063 |
| B1 plus prior schedule and ground opportunity | .063300 | .1032 | 17.48% | 6.991 |
| B2 plus visible inbound deviation | .063192 | .1092 | 18.20% | 6.993 |

**B2 minus B1** was −.000108 Brier (−.000204 to −.000024) and +.0019 minutes MAE (−.0196 to +.0262). B2 minus B0 was −.000304 Brier (−.000509 to −.000155) and −.0691 minutes MAE (−.1094 to −.0308). The incremental probability gain was small. Shared weather, airport conditions and selection may explain part of it.

Intervals resample paired losses in contiguous three-service-day blocks with replacement, truncating to 31 days. There were 1,000 valid replicates per contrast. Seven-day blocks gave −.000193 to −.000030 for B2 minus B1 Brier. Both are approximate and exclude model-selection uncertainty. Development lag sensitivity left 306,117, 266,783 and 192,582 pairs at 0, 5 and 15 minutes. Development ground limits of four, six and twelve hours retained 507,978, 521,450 and 640,726 pairs. Those sensitivity checks measure coverage only.

## 5. Recovery and reported attribution

A late inbound recovered when the adjacent observed departure left less than 15 minutes late. Of 70,578 late inbounds, 49,176 remained late. After an inbound below 15 minutes, 321,420 of 351,176 departures (91.53%) were below threshold. Rough independent-binomial 95% intervals are 29.98–30.66% and 91.43–91.62% respectively. Repeated tails and common shocks can make these intervals too narrow.

| Planned ground minutes | Recovered / late inbounds | Recovery | Median signed reduction |
|---|---:|---:|---:|
| 1–45 | 1,980 / 19,907 | 9.95% | 0 min |
| 46–90 | 10,473 / 37,623 | 27.84% | 9 min |
| 91–180 | 4,800 / 7,729 | 62.10% | 39 min |
| 181–360 | 4,149 / 5,319 | 78.00% | 56 min |

Short-turn pairs averaged 5.67 minutes of amplification. The longest band averaged 77.77 minutes of reduction. Signed reduction equals planned minus actual ground time by construction. Neither figure estimates the causal effect of increasing a schedule gap. We evaluate immediate successors only, with no claim of recovery beyond the observation window.

### Cause reporting, Jan 1–Feb 14

The [2025 BTS directive](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-39-technical-directive-reporting-time) defines eligibility and permits variation in attribution. The 784,280 scheduled rows partition as follows.

| Population | Count | Treatment |
|---|---:|---|
| Canceled | 19,616 | Separate cancellation codes |
| Diverted | 1,647 | Outside ordinary attribution |
| Ordinary arrivals below 15 minutes | 616,210 | Outside ordinary attribution |
| Missing ordinary arrival outcome | 0 | Unresolved |
| Ordinary late arrivals | 146,807 | Five components checked |

All 146,807 eligible arrivals had complete components, none were all zero, and each total matched arrival delay. No zero filling was used. Multiple categories were positive on 70,661 arrivals. Shares of flights overlap.

| Recorded category | Flights | Flight share | Minutes | Minute share |
|---|---:|---:|---:|---:|
| Carrier | 75,239 | 51.25% | 3,624,040 | 35.03% |
| Weather | 11,025 | 7.51% | 871,337 | 8.42% |
| National air system | 79,087 | 53.87% | 2,246,318 | 21.71% |
| Security | 657 | 0.45% | 14,869 | 0.14% |
| Late aircraft | 63,994 | 43.59% | 3,590,366 | 34.70% |

Of linked eligible late arrivals, 41,463 had both a late inbound and late-aircraft minutes, 9,763 had only a late inbound, 7,616 had only the attribution, and 35,759 had neither. Swaps, the 15-minute exposure definition and carrier reporting conventions can produce disagreements. Weather attribution does not capture every weather-related disruption.

## 6. Limits and next evidence

Evening departures and later diversions were particularly difficult. The [model card](model-card.md) describes subgroup errors. The [evidence file](evidence.json) records every forward candidate, test slice with sufficient support, interval and cohort. Development revision 3032d58 reproduced the earlier selection. March ran once at revision f00f901, run 20261225T000920788858-evaluate, after a prior structural audit and subsequent identity and schema checks. No test outcomes informed selection.

An airline validation would need assignment snapshots, pseudonymous tail identity, swaps, minimum ground times, event publication times and attribution rules. This US quarter establishes neither operational performance in Algeria nor benefits from an intervention.
