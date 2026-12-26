# Week 2 for Mohamed Charaf Eddine Deghboudj — Schedule forecasts and calibration

**Your question** — Can a model rank departures usefully even when its risk estimates are too high or too low?

**Your assignment** — Reproduce the schedule comparison, add the missing forward grouped baseline, isolate the effect of airport features and explain when risk estimates drift.

**What you owe the team by January 7, 2027** — A forward scorecard, calibration diagnostics and a reproducible explanation of the model choice.

Use this guide independently. It describes the released US pilot and a new development-only assignment. The sections below separate established findings from work you still need to implement. The three guides intentionally repeat the common protocol so that one file can brief a teammate or coding assistant without the original conversation.

## Part 1 — Understand the project and get a working copy

### 1.1 The decision behind the project

Imagine the operations desk looking ahead one hour. Which scheduled departures deserve attention? A useful forecast should rank flights, give probabilities that have an understandable meaning, and acknowledge when delay minutes are hard to predict. A warning alone does not tell the airline which action to take or how many minutes an action would save.

We work with US reporting carriers during the first quarter of 2025. A flight leg is one scheduled movement between two airports. A physical aircraft can perform several legs. An aircraft rotation is the sequence of those movements. This distinction gives us three questions with different populations.

| Question | Unit and target | What a defensible answer sounds like |
|---|---|---|
| A. Which departures are at risk? | Eligible observed departure, at least 15 minutes late, plus nonnegative lost minutes | Given the recorded schedule, how useful was a historical forecast one hour before departure? |
| B. Does delay carry forward? | Adjacent observed legs of one aircraft, then a narrower subset with an observable prior arrival | Assuming the realized assignment was known, did inbound information improve forecasts compared with the same planned connection? |
| C. What did carriers report? | Eligible late arrivals and their reported cause minutes | Which categories received minutes, how often did they co-occur, and where does attribution disagree with observed history? |

Study B is retrospective even after the time filter. The operating tail and the identity of the actual previous leg are known from completed records. A late aircraft could have been swapped. We lack timestamped assignment snapshots. Study C concerns reported explanations. It cannot identify every underlying cause.

**Worked example, entirely fictional.** A flight is scheduled to arrive at 10:00 and arrives at 10:40. The same aircraft is scheduled out at 11:10 and departs at 11:20. The incoming deviation is +40, the departure deviation is +10 and signed lateness shrinks by 30 minutes. The planned ground opportunity is 70 minutes, actual ground time is 40 and immediate recovery occurs because +10 is below 15. At 10:10, an hour before the scheduled departure, the incoming event was still in the future. Count this pair in the retrospective description if all continuity rules pass. Exclude it from every timed B arm. Never feed +40 to the 10:10 forecast.

### 1.2 Define the terms before writing code

- **Scheduled** means the plan in the historical file. Its exact version at decision time is unverified. The forecast cutoff is scheduled departure UTC minus 60 minutes, abbreviated T−60.
- **Actual gate departure and arrival** differ from takeoff and landing. Taxi time separates them. Our targets and turns use gate events.
- **Signed delay** is actual minus scheduled in minutes. A negative value means early. The event label is 1 when signed departure delay is at least 15. Lost minutes equal the larger of signed delay and zero. A missing measurement stays missing.
- **Eligibility** determines which rows can be evaluated retrospectively. A later cancellation, diversion, final tail or outcome can affect eligibility without being a permissible predictor.
- **Leakage** means a model benefits from information that the operational user could not yet have. A feature named “historical average” can leak when it includes the current day or the validation period.
- **Generalization** asks how well a fixed method performs later. Service-day folds mimic time passing. Random train/test splits can mix future disruptions and repeated routes into the past.
- **Coverage** is a numerator divided by a stated population. A smaller score on an easier subset is insufficient evidence of improvement. Write the denominator beside every rate.

An Algerian airline might want a future replication. The immediate evidence needed is a pseudonymous aircraft identifier, versioned schedule and assignment snapshots, actual gate timestamps with zones, swaps, minimum turns and delay-reporting rules. The current evidence cannot justify passenger rebooking, capacity promises, cost savings, automatic interventions or claims about Air Algérie.

### 1.3 Who owns which files?

| Owner | Branch | Implementation | Responsibility |
|---|---|---|---|
| Mohamed Charaf Eddine Deghboudj | `week2/schedule` | `flightdelay/w2_schedule.py` | Schedule models, forward references, calibration and subgroup errors |
| Wissal Oulem | `week2/rotations` | `flightdelay/w2_rotations.py` | Continuity, recovery, matched comparisons and timing sensitivity |
| Aymen Zahzouh | `week2/causes` | `flightdelay/w2_causes.py` | Attribution, disagreement, visual evidence and consistency checks |

Your branch is **`week2/schedule`**. Your work depends only on the checked-in pilot and the isolated Week 1 interface. Do not wait for a teammate's implementation. If a cross-check requires another team's output, use the original public evidence or an independent calculation against the shared Week 1 rows.

### 1.4 Start in PowerShell

1. Accept your invitation using the intended GitHub account. Mohamed already owns the project. Open the [public repository](https://github.com/mohamedeghboudj/flight-delay-propagation). Verify the owner and repository name before configuring Git. Anyone can read this repository. Write access and the project's data are separate.
2. Use an Anaconda PowerShell Prompt with Git and GitHub CLI available. Run the following checks individually. After each native command check its output and exit status. In PowerShell, `$LASTEXITCODE` should be zero after a successful native command. Stop the sequence at a failure. Do not paste authentication output into a ticket or an LLM.
3. If a program is missing, use the team's approved installation first. For GitHub CLI sign in interactively with `gh auth login --hostname github.com --web` if necessary. Never put a token in the repository URL.

```powershell
git --version
gh --version
gh api user --jq .login
conda --version
conda info --base
conda run -n base python -c "import sys; print(sys.version); print(sys.prefix)"
```

Compare the last path with the output of `conda info --base`. They must resolve to the same directory. Keep those paths private. Every Python command below uses **Conda base**. Do not create an environment, use system Python, install into a notebook kernel, upgrade Conda or replace shared dependencies automatically.

4. For a new clone, open the parent directory where you want your working copy. Run the next two commands once. Skip both if you already have a clone. In an existing clone, open its top-level directory directly.

```powershell
git clone https://github.com/mohamedeghboudj/flight-delay-propagation.git
Set-Location -LiteralPath .\flight-delay-propagation
```

5. Verify the tree. Read the local contributor rules. If an owner-maintained local master is present, read it in full privately before edits. It is intentionally absent from a public clone. No private prompt is required for this assignment.

```powershell
git rev-parse --show-toplevel
git status --short --branch
git remote
Get-Content -LiteralPath AGENTS.md
Get-Content -LiteralPath CONTRIBUTING.md
Get-Content -LiteralPath requirements.txt
```

A clean status shows branch information without changed paths. If other changes exist, identify their owner before switching. Do not reset, stash, clean, discard, force-push or rewrite work. Use `git remote get-url origin` to check the remote URL locally and keep any credentials private. It should identify the same owner and repository. Use a new clone if you need isolation.

6. Set or verify **your own** repository-local Git identity. Get the exact GitHub no-reply address shown under your account's email settings. Use a public display name or your login. Never use another member's identity. The local review script rejects author or committer addresses outside GitHub's no-reply domain. Run the following only in this repository.

```powershell
$login = gh api user --jq .login
$address = Read-Host 'Your GitHub no-reply address'
if ($address -notmatch '^[^@ ]+@users\.noreply\.github\.com$') { throw 'Check GitHub email settings' }
git config --local user.name $login
git config --local user.email $address
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
```

7. For a **new assignment**, update a clean local main and branch from it. If you are resuming, use `git branch -a` to find the existing branch, switch to it and inspect its diff. Do not create a second branch with the same assignment or overwrite remote history.

```powershell
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c week2/schedule
git rev-parse HEAD
```

Keep the starting commit in your private run notes. A failed fast-forward or unexpected owner requires coordination with Mohamed. Never disable branch protection.

### 1.5 Prove your installation works before changing anything

The release ran with Python 3.14.6, pandas 3.0.3, NumPy 2.4.6, scikit-learn 1.9.0, PyArrow 23.0.1 and tzdata 2026.2. The repository lists the remaining versions. Avoid blindly reinstalling a shared base. If imports fail, identify the missing package and review a base-only dry run with the environment owner. Record discrepancies before comparing numbers.

```powershell
conda run -n base python -c "from flightdelay.core import verify; print(verify())"
conda run -n base python -m unittest discover -s tests
conda run -n base python tools/notebook.py
git status --short
```

At the Week 1 checkpoint, 24 tests passed. Later teammate tests may increase that count. The notebook runner verifies the kernel and writes an executed copy under ignored `artifacts/`. Run it from the repository root, not inside the notebook directory. A nonzero exit or a changed public notebook means stop and investigate. If your first run fails, record which command failed before editing code. Do not fix unrelated modules on this branch.

### 1.6 Choose the route that matches your access

**Public-only route.** Start immediately with `reports/evidence.json`, the notebook, and fictional fixtures in `tests/`. You can implement pure functions, CLI parsing, invariants, public summaries and your methods note. A public aggregate cannot recover individual times, create new paired predictions or support a fresh fit. Mark those checks as pending local data. Send the owner the exact command to run against an authorized copy through the project handoff. Never manufacture evidence to fill a table.

**Authorized local route.** You need only the following original files. Keep them at the indicated paths, outside Git. If any are missing, use the public route until the data owner supplies approved access. A different airport list can change the cohort even if the filenames match.

```text
data/BTS/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_1.zip
data/BTS/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_2.zip
data/Others/airports.csv
```

1. Verify the names and read access. Keep the ZIPs compressed. Do not rename or modify raw files. Check that Git ignores both the inputs and generated products.
2. Close memory-intensive applications before a full local replication. The reference runner streams CSV batches and still needs memory for modeling. Run one job at a time. If the machine cannot finish, keep synthetic checks and flag the missing integration test. Never subsample unrelated flights to make a rotation ledger.
3. Run the following from the root. The command computes January and early-February outputs only. The February ZIP necessarily streams through the month. Rows dated February 15 onward are filtered before normalization and modeling. No March input or existing release receipt is required.

```powershell
git check-ignore -v data/Others/airports.csv work/week1.json artifacts/executed.ipynb
git ls-files -- data work artifacts private
conda run -n base --no-capture-output python -m flightdelay.week1
Get-Content -LiteralPath work/week1.json
```

The second command must print no paths. The runner must finish successfully. It creates a new local folder with a run receipt and places a pointer in `work/week1.json`. An old pointer can survive a failed run. Check the printed run ID against the pointer before relying on it. A previous success is no proof that the latest attempt succeeded.

4. Use `from flightdelay.week1 import development` in your module. It verifies the configuration, code dependencies, source and output digests, always returns `rid` and `day`, and can attach the observed link ledger. It returns **all scheduled rows**. Apply the population in Part 3. The original full-study commands have different dependencies. Do not run `check`, `prepare`, `train`, `calibrate`, `rehearse`, `freeze` or `evaluate` as a substitute for this route.
5. If the source hash changes, investigate the input edition. If a dependency changes, rebuild Week 1 with the reviewed version. Never edit a manifest or adjust an expected number to hide drift. Use [the isolated checkpoint](../week1.md) for diagnosis.

## Part 2 — Reconstruct the pilot and understand what it established

### 2.1 Project state and evidence trail

The original team ran ahead of the calendar. The first release already includes model comparisons, a calibration decision, a frozen test, a cause study and a historical demonstration. On December 26 the Week 1 reproduction established that the development inputs still produce the same reference forecasts. Week 2 is an independent audit and extension of that work. It is **not a second attempt at model selection**. March has already been scored once. Preserve both good and disappointing results.

| Checkpoint | Where to look | What to verify |
|---|---|---|
| Input specifications | [Data contract](../data.md) and `configs/pilot.json` | Expected header, periods, assumptions, budgets and seed |
| Clocks and features | [Feature definitions](../features.md), `flightdelay/inputs.py`, `clocks.py` and `prepare.py` | Meaning of a row, clock conversion and exclusion order |
| Study design | [Protocol](../protocol.md) and [selection record](../selection.md) | Cutoffs, lag, selection criteria and what was fixed before testing |
| Development replication | [Week 1 checkpoint](../week1.md) and `flightdelay/week1.py` | Real-data route, comparisons and local output locations |
| Released results | [Study](../../reports/study.md), [model card](../../reports/model-card.md), [operations brief](../../reports/operations.md) | Numerators, exclusions, uncertainty and failure cases |
| Machine-readable results | [Evidence](../../reports/evidence.json) and [clean notebook](../../notebooks/01_study.ipynb) | Review each quantity directly, without trusting prose alone |

The released development revision is `3032d58`, the single-use scoring revision is `f00f901`, and the published release is `4bb6f39`. The aggregate JSON records run `20261225T000920788858-evaluate`. Week 1's isolated command was introduced at `f1ab7af`. The local project clock began December 25, 2026, Africa/Lagos. Week 2 runs January 1–7, 2027. You can begin early. The final deadline remains January 14 inclusive. Do not confuse these working dates with 2025 flight service dates.

### 2.2 Why these sources?

The monthly US reporting-carrier table contains schedules, actual events, a tail identifier, signed minutes, binary flags, cancellations, diversions and five reported cause components. It supports the three questions on a coherent flight-leg population. The airport reference supplies IANA time zones, subject to code matching and historical validity.

The team chose the monthly source to keep the schedule, observed outcomes and attribution aligned. Do not pool it with annual extracts or treat overlapping collections as independent tests. A precomputed rate needs evidence of when it was calculated. A supplied aircraft graph needs verified edge construction and coverage. Registration details add privacy risk. A weather measurement time alone cannot establish when an observation was available. Keep weather joins, registries, graph packages and external aggregates outside this pilot.

### 2.3 How one scheduled row becomes eligible

1. **Parse the release.** Each monthly archive has its expected CSV and an HTML dictionary. Treat the HTML as text. Validate the ordered 109 named fields and final blank field. CSV quoting matters because text can contain commas. Preserve raw codes and clocks as strings. Inspect the actual service-date format, which uses hyphens. Read months numerically. The isolated runner never needs a March path.
2. **Identify an occurrence.** The source file hash plus ordinal identifies a raw occurrence in a particular release. Within this pilot, `rid` encodes month and ordinal. It is a private join key and tie-breaker. It is not an aircraft ID. The business key combines service day, reporting carrier, flight number, origin and destination airport IDs and scheduled departure. A recurring flight number can appear daily and on unrelated aircraft.
3. **Handle duplicates.** The existing code computes a whole-record digest. Keep the first exact copy. Exclude conflicting records sharing a key. Preserve their audit reasons. A duplicate airport reference must never multiply movements. No conflicting eligible keys were observed in this pilot.
4. **Resolve time.** Map airport IATA codes to unique usable IANA zones. Keep stable BTS airport IDs for continuity. Local HHMM is a clock, so 0955 to 1005 is ten minutes. Treat 0000 as the start of the service date and 2400 as the following midnight. Reject impossible minutes. Leave ambiguous fall-back and nonexistent spring-forward times unresolved. The synthetic tests cover the March 9 US transition without opening the March data.
5. **Separate plan and execution.** Internal time is UTC minutes since January 1, 2025 at 00:00 UTC. `std` is scheduled departure. `sta` is scheduled arrival from planned elapsed minutes, checked against the destination clock. With missing elapsed time, the code requires a unique plausible destination date within 20 hours. Actual times cannot choose the plan. `cut = std - 60`. Actual departure `atd = std + DepDelay`. Actual arrival `ata = sta + ArrDelay`. Check both local clocks and whether `ata - atd` agrees with actual elapsed minutes. In pandas use `d["std"]` and `d["tail"]` because dot notation can resolve to DataFrame methods.
6. **Define labels.** `DepDel15 = 1[DepDelay >= 15]` and `DepDelayMinutes = max(DepDelay, 0)`. Never impute labels. Zero is genuine. Gate return, missing labels, schedule conflicts, cancellation and diversion can overlap. The exclusion waterfall gives a single prioritized reason per row. A missing departure label on a canceled flight is not another exclusion.
7. **Use the correct filter.** Study A uses `eligible` after key, status, cancellation, schedule, target and observed gate checks. A departure already gone at the cutoff is excluded. Valid departures that later divert remain in A. `leg` is stricter and requires consistent timing and an ordinary completed leg, excluding unresolved returns and diversions. The cause population uses its own arrival-based rule. Never use the `leg` or `matched` restriction to improve A's apparent scores.

| Development measure | January | February 1–14 |
|---|---:|---:|
| Scheduled | 539,747 | 244,533 |
| Canceled | 16,312 | 3,304 |
| Excluded for unresolved scheduled departure | 2,889 | 1,299 |
| Eligible for Study A | 520,546 | 239,930 |
| Late departures | 94,655 | 44,028 |
| Late rate | 18.18% | 18.35% |
| Signed delay 99th percentile | 203 min | 201 min |

The high percentiles show why severe cases need a separate error check. The airport reference lacked a usable PBI mapping. A departure can still have a credible origin clock when its destination clock is unresolved. This is why a flag for any missing endpoint is broader than the scheduled departure exclusion. Never guess a zone using a nearby city. Report selection limits alongside the results.

### 2.4 How we prevented a glimpse into the future

**Three date concepts matter.** Partition by the local origin service date, determine availability on the UTC timeline, and distinguish the event from its reporting time. The lag is a scenario for an internal operational feed. The historical BTS monthly files were released later.

| Validation service dates | Candidate training dates | Training after purge | Validation | Late events |
|---|---|---:|---:|---:|
| Jan 15–21 | Jan 1–14 | 229,414 | 115,628 | 18,756 |
| Jan 22–31 | Jan 1–21 | 345,629 | 168,507 | 22,042 |
| Feb 1–14 | Jan 1–31 | 512,359 | 239,930 | 44,028 |

The table is for A. For B, split again on its matched population. The configured day ranges are inclusive, `(15,21)`, `(22,31)` and `(32,45)`. Let t be the earliest decision in each validation cohort. Training needs both `cut < t` and `atd + 15 < t`. Equality is excluded for training. The inbound observation in B uses an inclusive event-availability cutoff instead. Using a 15-minute departure-label lag and a five-minute inbound-publication lag serves two different purposes.

Study A uses the recorded carrier, origin, destination, local weekday, sine and cosine of scheduled clock time, planned elapsed minutes and distance. The tree omits high-cardinality station codes. Train imputation, scaling and category encoders only on training rows. A previously unseen category must be safe. Exclude actual times, elapsed outcomes, wheel events, taxi time, final tail, prior pairing, linkage flags, attribution, current cancellation or diversion, and variables derived from them. Test with a fixed set of eligible IDs. If masking outcomes changes a schedule forecast, investigate leakage before proceeding.

### 2.5 What the model comparisons mean

The constant assigns the training event rate to each row. The training median is the baseline for absolute minute loss. Logistic regression uses sparse one-hot features with C = 0.1. Ridge uses alpha 100 and clips negative predictions to zero. The constrained histogram tree uses 50 rounds, seven leaves, minimum leaf size 200, learning rate 0.05, L2 penalty 2, seed 42 and no random early-stopping split. Categorical features are one-hot encoded. No random split, oversampling or validation resampling is part of model fitting.

| Validation block | Constant Brier | Logistic Brier | Tree Brier | Median MAE | Ridge MAE |
|---|---:|---:|---:|---:|---:|
| Jan 15–21 | .140721 | .138507 | .137031 | 11.932 | 22.123 |
| Jan 22–31 | .119302 | .120950 | .119302 | 9.736 | 19.423 |
| Feb 1–14 | .149835 | .148831 | .147320 | 14.151 | 21.118 |

Use full precision from the evidence. The displayed second-fold tie hides a tiny difference. Brier is the average squared difference between predicted probability and the binary outcome. Smaller is better. AP is average precision over ranked risks, with prevalence as a reference. Do not substitute trapezoidal area under the precision-recall curve. Precision answers how many alerts were true. Recall answers how many delayed flights the alerts captured.

A capacity analysis pools forecasts by UTC decision hour and takes the top ceiling of 5%, 10% or 20%, breaking ties using a fixed outcome-free ordinal. Label this retrospective. An early forecast cannot know every score later in that hour. A threshold replay instead evaluates each flight at its own decision time. The fixed February 3 replay gave zero warnings among 1,255 forecasts with 183 subsequent delays. It illustrates why thresholds require monitoring.

Mean absolute error (MAE) describes average absolute misses in minutes. RMSE gives large misses more weight. Signed bias uses prediction minus outcome. A zero median minimizes typical absolute loss here but leaves severe cases badly underestimated. It is not expected delay. The boosted median tied zero in all development folds. Ridge lost on MAE even though a squared-error model can behave differently under RMSE.

The schedule tree had the lowest mean validation Brier, but the interval for the pooled difference versus prevalence included zero. The team kept it for its consistent ranking gains and reported the uncertainty. Early overprediction was large. A sigmoid fitted on February 15–21 worsened the February 22–28 check from .110855 to .143853 Brier. It was rejected. The final uncalibrated threshold was about .242076. These choices are fixed.

### 2.6 What the rotation and attribution results mean

Sort the full observed movement ledger by normalized physical tail and actual UTC departure. Keep potential breaks such as cancellation barriers. Check immediate neighbors only. Require same carrier, same observed tail, previous destination ID equal to new origin ID and reliable chronological order with no overlap. Refuse ties, uncertain order, incomplete movements and nonpositive planned turns. The primary upper bound is 360 minutes. A different service day can still be legitimate. A missing next leg means censoring. An observed link cannot rule out an unrecorded movement.

Among **760,476** eligible development departures, **521,450** had acceptable links. Of **88,051** linked late inbounds, **29,005** had a successor below 15 minutes. Only **266,783** links were visible under `prior actual arrival + 5 <= cut`. Late departures were much less common there than among omitted links. The B experiment retrains a schedule-only B0 on that narrower population, adds prior origin, prior planned duration and planned ground opportunity in B1, then adds visible prior signed arrival deviation in B2. B2 minus B1 isolates the extra measured deviation conditional on the assumed pairing.

For causes, the [2025 BTS reporting directive](https://www.bts.gov/explore-topics-and-geography/modes/aviation/number-39-technical-directive-reporting-time) and [field definitions](https://transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ) are the references. Ordinary arrivals 15 or more minutes late are the main reporting population. Canceled flights have separate codes. Of 146,807 eligible development arrivals, all five components were present and reconciled to arrival delay. More than one component was positive for 70,661. Carrier reporting conventions and swaps complicate comparison with observed inbound lateness. Recorded weather minutes cannot measure all weather-related disruption.

### 2.7 What is already final

In the published March summary, 112,866 of 590,553 eligible departures were late. The tree scored .148947 Brier compared with .154720 for prevalence and .149418 for the grouped reference. The difference versus the grouped reference was uncertain. Logistic scored .148486, slightly better than the tree. The team did not switch winners after seeing March. Zero-minute median MAE was 14.872 overall and 145.26 for departures delayed by at least an hour.

Among 70,578 linked late March arrivals, 21,402 recovered immediately (30.32%). On 201,683 timed matched departures, B2 minus B1 Brier was −.000108 with an approximate three-day paired block interval from −.000204 to −.000024. The minute MAE difference was +.0019, with an interval spanning zero. These are small conditional differences, subject to dependence and selection.

**Boundary for your assignment.** You may read approved aggregate evidence and use January 1 through February 14 for new diagnostics. Leave the later February data, March inputs, individual test predictions, fitted bundle, freeze receipts and release evidence unchanged. Do not select another month, rebuild the lock, tune using final outcomes, claim a new independent test or open any serialized download. The public test summary exists to explain the pilot. It must never enter your training or parameter choices.

## Part 3 — Implement your Week 2 assignment

### 3.1 Your deliverables and boundaries

**Mohamed Charaf Eddine Deghboudj**, Reproduce the schedule comparison, add the missing forward grouped baseline, isolate the effect of airport features and explain when risk estimates drift.

The following paths and commands describe **new work for you to create**. They are not features already installed. Keep your implementation self-contained in these three public files.

| Path | What belongs there |
|---|---|
| `flightdelay/w2_schedule.py` | Small, named, independently testable functions plus your command-line entry point |
| `tests/test_w2_schedule.py` | Deterministic synthetic tests and public-evidence checks |
| `docs/w2_schedule.md` | Methods, evidence references, limitations, failed checks, findings and reproduction steps |

Run receipts and any plots or row-level products go in a **new ignored run folder** via `flightdelay.core.run`. If a figure is already based entirely on approved public summaries, include its generation code and written interpretation. Keep new data-derived artifacts local for owner review. Do not commit a working directory, private run log, model, individual flight example, screenshot, executed notebook or newly computed private breakdown.

Do not edit the pilot configuration, core package files, tested fixtures, main notebook, public evidence, guides, workflows, dependency versions or a teammate's paths. If a genuine defect appears, write a minimal synthetic reproducer in your test file, explain which result it threatens, and alert Mohamed before merging. Do not change the historical pipeline to make a test pass.

### 3.2 Build a safe entry point first

1. Confirm `git branch --show-current` prints `week2/schedule`. Check that your three new paths do not already contain another contributor's changes. Open the repository in your editor. Create the three files with exactly the spellings above.
2. Read the source of `flightdelay/core.py`, `flightdelay/week1.py`, `tests/test_contract.py` and your task-specific modules listed below. Run `git status --short` before and after edits. A teammate should be able to review every changed line.
3. In the implementation file start from the following interface. The explicit exceptions below keep an unfinished implementation from being mistaken for a successful experiment. Replace both exceptions with the steps in your assignment before delivery.

```python
import argparse
import json
from pathlib import Path

from .core import prior, require, run, save, sha
from .week1 import development


def public_summary(evidence):
    raise NotImplementedError("Implement the aggregate checks first")


def local_analysis(folder, info):
    raise NotImplementedError("Implement the local analysis and its invariants")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=["public", "development"])
    args = parser.parse_args()

    def execute(folder, info):
        source = Path("reports/evidence.json")
        info["mode"] = args.mode
        info["evidence_digest"] = sha(source)
        evidence = json.loads(source.read_text(encoding="utf8"))
        result = public_summary(evidence)
        save(folder / "summary.json", result)
        if args.mode == "development":
            parent, receipt = prior("week1")
            info["parent"] = parent.name
            info["inputs"] = receipt["inputs"]
            local_analysis(folder, info)
        info["files"] = {p.name: sha(p) for p in folder.iterdir()
                         if p.is_file() and p.name != "run.json"}

    run("w2_schedule_" + args.mode, execute)


if __name__ == "__main__":
    main()
```

4. Keep imports free of side effects. Reading a module must not open files, run a training job, change Git or unlock anything. Public mode reads only the approved aggregate JSON and normal project configuration. Inspect its keys before computing anything.

```powershell
conda run -n base python -c "import json,pathlib; d=json.loads(pathlib.Path('reports/evidence.json').read_text(encoding='utf8')); print(list(d)); print(list(d['folds'][0]))"
```

5. Validate required fields with `require(condition, message)`. Write native Python numbers to JSON. Convert NumPy scalars using `int` or `float`. A metric with no denominator must become `None` plus a reason. The writer rejects NaN and infinity. A structural inconsistency is an error with a nonzero exit. An unexpected scientific finding is a result to explain.
6. Use small pure functions for each transformation. Start with hand-computable examples in the test file. Reuse the pattern in the existing tests. With `unittest discover -s tests`, the existing fictional builders can be imported from `test_contract`. Keep tests independent of private files. Never paste real rows into a fixture.
7. Execute public mode and test it before running development mode. A failed run leaves its own incomplete or failed receipt. Fix the cause, preserve that record and use a fresh run. Do not report a previous successful pointer as the current result.

### 3.3 January 1 — Reconstruct the model comparison without training

Read `flightdelay/models.py` in order from `COLS` through `train`. Read `metrics.py`, then only the definitions of `group_reference` and `group_predict` in `calibration.py`. The original training procedure exists. Your contribution is to make the comparison fairer and explain the earlier failures. Do not repeat the calibration run or choose a replacement model.

Implement `public_summary(evidence)` first.

1. Extract `evidence["folds"]`. Keep rows with `arm == "A"`. Require one row for each combination of `constant`, `linear`, `tree` and the three configured validation ranges. Use the tuple `(lo, hi, model)` as a key. Reject duplicates, missing blocks and extra model names. Reordering the input must not change the answer.
2. Confirm equal training sizes, training events, validation sizes and validation events across candidates within each block. Count validation observations once per block. Adding all nine row counts would triple the denominator.
3. For each row preserve `features`, `seconds`, `train_n`, `train_events`, `valid_n`, `valid_events`, `train_brier`, `valid_brier`, `train_mae`, `valid_mae`, `AP` and `recall10`. Compute validation minus training loss, then validation loss minus constant loss on the same block. Negative differences versus the constant favor the learned model.
4. For each candidate compute the unweighted mean, sample standard deviation with denominator two for three folds, and largest validation loss with its date range. Report the number of strict wins against the constant. Also compute a flight-weighted mean for Brier and MAE using validation sizes. Label the two means. The original choice used equal fold weights. Do not average AP scores and call that pooled AP.
5. Check that January 22–31 logistic Brier is worse than constant, even though its AP is higher. The constant assigns the same score to every flight, so the individual-level AP reference is event prevalence. A model can rank flights better and still misstate probability levels.
6. Distinguish computation cost from predictive quality. Summarize the recorded fit seconds and feature counts. A laptop run will vary in speed. Reject negative time, but never require the same runtime.
7. Save the fold and candidate tables into your public summary. Include a field explaining why uncertainty for a paired row-level loss contrast requires the local route.

### 3.4 January 2–3 — Reproduce the forward models and add a fair reference

Use the same eligible observations, fold boundaries and seeds. The original full-study code also compares a grouped reference at the final test. The missing development comparison is your responsibility.

```python
from .models import COLS, split, fit, predict
from .calibration import group_reference, group_predict
from .metrics import scores
from .core import C

d = development(COLS)
a = d.loc[d.eligible].sort_values("rid", ignore_index=True)
require(len(a) == 760476 and a.rid.is_unique, "Check source and eligibility")
for lo, hi in C["folds"]:
    t, v = split(a, lo, hi)
    require(t.atd.max() + 15 < v.cut.min(), "Immature training label")
    require(t.cut.max() < v.cut.min(), "Overlapping decision")
    base = fit(t, "A", "constant")
    groups = group_reference(t)
    p, minutes = group_predict(groups, v, base)
    grouped_metrics = scores(v, p, minutes)
```

This fragment belongs **inside your development function**. Extend the loop to collect all results. The functions return arrays in validation order. Keep an untouched copy of `v.rid` and check its equality before every comparison. A vector of the right length in the wrong order corrupts a paired result.

For the grouped probability, use carrier and local four-hour block, exactly as the helper does. If a training cell has n departures, k events and training prevalence p, estimate `(k + 100*p)/(n + 100)`. A cell with 10 departures, 4 events and p=.20 gives 24/110, about .21818. The 100 pseudo-observations shrink small groups toward the overall rate. Group minutes use the training group median. An unseen group falls back to the overall training prevalence and median. Use no validation labels to form the table. Never attach the training group's own outcome rate as a training-row feature.

Within each fold, fit `constant`, `linear` and `tree` using `fit(t, "A", family)`. Call `predict` separately on train and validation, then `scores`. Record fit seconds with a monotonic clock and the number of encoded features. Keep training and validation metrics separate. Compute the grouped reference on validation only. A same-table training score for that reference is contaminated unless you implement strictly earlier-only cross-fitting. Mark it unavailable. Compare reproduced validation counts exactly and Brier and MAE to the public values with absolute tolerance 0.000001. If a reproduction misses this threshold, retain the mismatch, check version and data drift, and pause interpretation.

### 3.5 January 4 — Isolate the effect of station codes

The original linear model uses origin and destination codes. The constrained tree excludes both. A tree-versus-linear difference mixes learner and input differences. Design **one** controlled contrast, without changing the release implementation.

1. Restrict the experiment to a second logistic fit with the same C, solver, maximum iterations, tolerance, seed and natural prevalence. Keep every calendar, time, duration, distance and carrier field identical. Do not use outcomes to choose which stations to remove.
2. Make copies of t and v. Set both `Origin` and `Dest` to a single fictional constant string in both copies. Use the existing linear path. The two resulting constant indicators carry no varying airport information. State that this masks the codes and leaves possible route information in duration and distance. Alternatively implement a local transformer dropping the codes and verify the other encoded columns are unchanged. Use just one strategy for all three folds.
3. Fit only on the masked training copy. Predict only on its corresponding validation copy. Confirm equal IDs, dates, targets and row order to the full logistic fit. Verify the original frames are unmodified. Compare probability outcomes only for this diagnostic.
4. Save per-row squared-error differences privately and use `interval(v.day, differences, block)` from `flightdelay.metrics` for blocks 3 and 7. Require the day vector and losses in identical order. A full seven-day block across a seven-day fold has only one possible start, so its interval is degenerate. Report it as uninformative. Use the combined contiguous validation period for the main descriptive interval, and label the refits across folds.
5. In your interpretation, explain what would weaken the hypothesis that station codes help. For example, a gain confined to one block with a zero-spanning interval is weak evidence. Do not promote a diagnostic model to production.

### 3.6 January 5–6 — Explain calibration, capacity and failures

Produce these local files in addition to the public summary.

| File | Content |
|---|---|
| `forward_scores.json` | Fold definition, maturity checks, reference, linear, tree and grouped metrics, feature counts and times |
| `station_contrast.json` | Paired masked-minus-full losses, signs, sample sizes, 3- and 7-day uncertainty and limitations |
| `risk_bins.csv` | Fold, model, fixed bin limits, count, event count, mean forecast, observed frequency and signed calibration gap |
| `error_slices.csv` | Time band, weekend, carrier or route familiarity with counts, events, risk, Brier, MAE and severe support |
| `calibration.png` | Observed frequency versus forecast risk, equality line, counts, window and population |

Use fixed intervals from 0 to 1 in steps of .1 and include both endpoint values in the complete partition. Keep empty bins as “no observations”. A risk of .20 means approximately one event in five similar forecasts if calibrated. Calculate `mean(p) - mean(y)`. Positive values mean overprediction. Multiplying by the block size gives the approximate excess number of predicted events, not the number of false alerts.

Flag absolute calibration gaps above .02, AP declines over .01 and 10% recall declines over .02 versus the appropriate reference. Identify which folds change the conclusion and whether the constant is also miscalibrated. Use the existing capacity implementation, which ranks inside each UTC decision hour with stable tie-breaking. Report realized review share when rounding small groups. Keep this separate from a sequential threshold. Do not choose a fresh threshold using the validation outcomes.

For each fold, derive route familiarity only from the training origin-destination pairs. Compute local time bands with `minute // 360` and document midnight handling. Derive weekend with `(day + 1) % 7 >= 5` for this 2025 pilot only. Pool or suppress slices with fewer than 200 flights. Show sample and event counts, including severe support. In particular, explain the zero median versus ridge trade-off on the full validation cohort and on the ≥60-minute subset. Never remove the severe cases from the headline number.

Leave the second half of February closed. Review the existing decision to reject sigmoid calibration using the published selection and report only. Discuss why a score can be competitive on Brier, inadequate on severe-delay duration and useful for ranking at the same time.

### 3.7 January 7 — Specific tests and stopping criteria

Add at least one test for each behavior below before handoff.

- Missing, duplicated or permuted fold rows. A missing row raises an error, an ordering change preserves the summary.
- The hand-computed 24/110 group probability and an unseen group falling back to training prevalence and median.
- Change every validation label after fitting. Predictions and training transformations must remain unchanged. A deliberately full-table rate should fail this test on a constructed example.
- Verify the masked-station transform leaves the original training and validation frames intact. Check that the model handles an unseen station and never receives a tail or actual departure.
- For probabilities [0.2, 0.8] against [0, 1], Brier is .04. Check 0, 1, empty bins and a single-class block. AP is unavailable on a one-class block under the project convention.
- Create one hour with 11 forecasts and verify that the 10% rule takes two. Test tied scores with deterministic IDs. Test a deployment threshold separately.
- Check the paired loss sign, identical row order, a deliberately reordered prediction vector and insufficient days for an interval.

Stop after a verified three-fold scorecard, one controlled contrast and the diagnostic tables. If results disagree with expectations, write the disagreement and strongest alternative explanation. A new tuning sweep, replacement winner or second holdout would answer a different question.

### 3.8 Run the checks and interpret failures

First run your own tests and public mode. These commands assume you have implemented the new module. Run at the repository root. Do not invoke a package file as a standalone script.

```powershell
conda run -n base python -m unittest discover -s tests -p "test_w2_schedule.py" -v
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode public
Get-Content -LiteralPath work/w2_schedule_public.json
```

If you have the authorized Week 1 outputs, run the local mode next.

```powershell
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode development
Get-Content -LiteralPath work/w2_schedule_development.json
```

Read the printed run folder. In its `run.json` verify the stage, date, status, input digests, parent run, seed, feature list where relevant, code revision and versions. Check all expected products exist. Preserve run-specific outputs locally. Public and development modes have distinct pointers so one cannot masquerade as the other.

| Symptom | What to do |
|---|---|
| Module missing | Check working directory, exact file spelling, branch and whether the new file has actually been implemented |
| Base check fails | Compare the resolved prefixes again. Reopen a Conda-enabled PowerShell prompt. Do not switch interpreters |
| Missing Week 1 receipt | Use public mode first. With approved inputs, run the isolated Week 1 command and verify its new pointer |
| Missing column or wrong population | Examine column names, service-day bounds, entry filter, source edition and join cardinality. Never silently fill or drop failed rows |
| Slight score difference | Compare IDs, sample size and event count first, then versions, seeds, sorting and precision. Report the discrepancy instead of widening a tolerance |
| Excellent but implausible result | Check target aliases, timestamps, fitted preprocessing, duplicate rows and group leakage. Reproduce the issue using fictional data |
| Memory or dependency problem | Read fewer columns, run serially and keep only one fold live. Report an incomplete local check if still blocked |
| Git complains about ownership or permissions | Verify the clone location and its owner. Use your own clean working copy. Do not globally trust all directories or push to a different account |

### 3.9 Explain your findings so another person can reproduce them

Use these headings inside `docs/w2_schedule.md`. Fill each one before opening the PR.

1. **Question and boundary.** State the user, unit, eligible population, dates and excluded cases. Identify any hindsight assumption.
2. **Inputs and algorithm.** Give the exact commands, starting commit, public source fields, local prerequisites and definition of each derived quantity. Explain information timing.
3. **Evidence.** Show the public reference, your independent check, the difference and your conclusion. For a table give units, denominator and missing cases. Interpret one surprising result and a plausible alternative explanation. Do not publish new data-derived results until approved.
4. **Quality and failures.** List tests, actual number run, checks deliberately made to fail, uncertainty, sensitivity and unresolved defects. Distinguish tests of fictional data from checks of actual records.
5. **Limitations and handoff.** Describe what is unsupported, what would change the conclusion, how to reproduce and which checks still require local data. Make the conclusion understandable without opening source code.

**Using an LLM safely.** Provide this guide and the relevant public interfaces. Ask for its proposed input columns, availability times, denominator, output paths and one failing test before accepting code. Review every diff. Reject generated performance numbers, imaginary fields, unrequested dependency changes, placeholder tests and code that opens the holdout. Require the assistant to explain why each assertion would catch a real mistake. If it cannot explain a calculation, work the fictional example manually. Do not send private instructions, terminal logs containing paths, flight records, model artifacts or credentials to an external model.

### 3.10 Finish, commit and open one pull request

1. Check all three new files by reading them. Remove debug printing of individual rows, machine paths and notebook outputs. Confirm public notes contain only approved evidence or explicitly fictional examples. Run the full tests and clean notebook before staging anything.

```powershell
conda run -n base python -m unittest discover -s tests
conda run -n base python tools/notebook.py
git status --short
git diff --check
git ls-files -- data work private artifacts
```

2. Inspect untracked files directly because a normal diff omits them. Stage only the three reviewed paths. Verify their exact contents in the index. The last command checks the entire staged tree, including no-reply Git identity, prohibited paths, relative links and notebook outputs.

```powershell
git add -- flightdelay/w2_schedule.py tests/test_w2_schedule.py docs/w2_schedule.md
git diff --cached --name-only
git diff --cached --check
git diff --cached
conda run -n base python tools/review.py
```

3. If unexpected files appear, stop. Never unstage someone else's changes or force-add an ignored output. If an edit is needed, restage only the corrected path and repeat the checks. If everything passes, create a local commit. Re-run the relevant mode on the clean commit if you need the receipt to point to that exact revision. Never commit the receipt itself.

```powershell
git commit -m "Audit schedule evidence for the Week 2 pilot"
git status --short --branch
git log -1 --oneline
git push -u origin week2/schedule
gh pr create --base main --head week2/schedule --title "Week 2 | Schedule forecasts and calibration" --web
```

4. In the browser, verify the base is `main`, the head is your branch, and the file list is correct. Fill the template with the research question, dates, cohort, exact commands, tests, measured outcome or pending status, leakage checks and limitations. Submit once. If the browser does not open, use GitHub's Compare and pull request page with the same base and head. Do not add assignments, invitations or review requests through automation.
5. Inspect the required **Public files** check on the PR. GitHub performs publication hygiene only. It cannot certify the science. Fix any problem on the same branch, rerun local checks and push another reviewed commit. Never bypass protection. Leave the PR for integration after review.

**Definition of done.** Your branch stands alone, the public command runs without private inputs, negative tests fail for the intended reason, the complete test suite passes, and the methods note describes exactly what was tested. The data-dependent milestone is complete only when a verified development run exists. If you lack the inputs, mark that gate pending, supply the owner with the exact local command and keep the PR honest about what remains.

### 3.11 Close the team milestone after your own PR

Your schedule branch must work in isolation. As owner you also have one integration check **after** the three independent reviews. This check can wait for teammates without blocking the development of your own branch.

1. Inspect the three PRs on GitHub. Confirm each branch changes only its module, tests and methods note. Read the research claim, date bounds, paths and failed-run disclosures. Verify each required check on the exact head. Inspect all code before executing a contributor's PR locally. Never expose private inputs to an unreviewed branch. Ask for fixes on the originating branch.
2. For each reviewed PR check the public command, the negative tests and reproducibility on a development machine. Use the same approved Week 1 inputs for any data-dependent work a teammate could not verify. Resolve failed checks before accepting a result. Keep local outputs private. Use the protected merge path on GitHub. Never bypass the required check.
3. On a clean, synchronized main after integration, run the sequence below one command at a time. Stop at the first failure. The new modules will only exist once the three tasks have landed.

```powershell
git switch main
git pull --ff-only origin main
git status --short --branch
git rev-parse HEAD
conda run -n base python -m unittest discover -s tests
conda run -n base python tools/review.py
conda run -n base python tools/notebook.py
conda run -n base --no-capture-output python -m flightdelay.week1
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_rotations --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_causes --mode public
conda run -n base --no-capture-output python -m flightdelay.w2_schedule --mode development
conda run -n base --no-capture-output python -m flightdelay.w2_rotations --mode development
conda run -n base --no-capture-output python -m flightdelay.w2_causes --mode development
git status --short --branch
```

4. Verify each status, code revision, source digest, output digest and parent. The three development receipts must refer to the same new Week 1 run. Reconcile scheduled and eligible totals, linked and matched counts, arrival-based eligibility and each forward cohort with the guides. A cause count need not equal a departure count. Verify the published protocol, selection and pilot configuration against the original release with `git diff 4bb6f39 HEAD -- configs/pilot.json docs/protocol.md docs/selection.md reports/evidence.json`. Investigate any difference.
5. Record the reviewed main revision, exact receipts, tests, failures, model settings, scope and limitations in the owner's private project record. Treat this as the reviewed Week 2 development snapshot. The one-use pilot freeze and test are already complete. Do not run a new freeze, scoring job or model selection. If a reproduction fails, leave the affected gate incomplete, document its impact and correct the defect through a separate reviewed PR. Keep optional extensions deferred until the required work is fully verified.
