# Model card · Q1 2025 pilot

**Use.** Historical ranking of departure risk one hour before the recorded schedule. The separate matched experiment assumes the actual aircraft was already known. Neither model supports autonomous decisions, savings estimates, passenger rebooking, crew or fleet changes.

**Fit.** Train on Jan 1–Feb 14 with UTC event purges. March remains the single final period. The schedule tree has 50 boosting rounds, seven leaves, learning rate .05, minimum leaf size 200 and L2 penalty 2. Low-cardinality one-hot features and standardized schedule quantities exclude station codes from the tree. Linear comparators use sparse one-hot categories, including airports. Logistic C=.1. Ridge alpha=100. Negatives are clipped to zero for ridge. The chosen magnitude model is the training median. It cannot estimate expected minutes.

**Validation.** Three expanding forward folds preceded a two-block calibration trial. Raw risk beat the sigmoid on the second block, yet still overpredicted by 5.43 percentage points there. The schedule tree underestimated overall March risk by about one point. Logistic regression did better on final Brier. See the [full results](study.md) and [all aggregate slices](evidence.json).

| Selected March slices | Flights | Observed | Predicted | Minute MAE |
|---|---:|---:|---:|---:|
| Scheduled 06–11 local | 227,592 | 11.8% | 13.5% | 9.47 |
| Scheduled 18–23 local | 137,167 | 27.5% | 22.4% | 20.92 |
| Weekend | 186,490 | 21.9% | 18.9% | 18.01 |
| Unseen endpoint pair | 2,142 | 20.0% | 19.0% | 16.21 |
| Lower traffic tier | 6,316 | 17.7% | 17.6% | 19.93 |
| Later diverted | 1,625 | 34.3% | 18.8% | 34.51 |
| Excluding diversions | 588,928 | 19.1% | 18.1% | 14.82 |

Carrier-specific observed risks ranged from about 12.8% to 24.3%. The largest carrier-specific Brier was about .181. Traffic tiers rank training origins by frequency and partition airports into thirds. Suppress slices below 200. Diversion and linkage are evaluation filters only. The all-flight tree overpredicted on matched cases (19.1% versus 6.9%), illustrating selection. Comparing that subgroup to a different training population would confound the effect of inbound information.

**Invalidation conditions.** Changes to schedule availability, reporting coverage, time-zone mapping, attribution, assignments or event lag require revalidation. Probabilities may drift with network disruptions. The matched model cannot be run on aircraft without observed prior arrivals. Performance uncertainty covers day variation in this quarter only.
