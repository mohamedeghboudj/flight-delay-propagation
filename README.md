# Flight delay and aircraft recovery

How often does a late inbound aircraft recover by its next departure? Can the recorded schedule identify flights worth monitoring an hour before departure?

This project compares schedule forecasts with a separate retrospective experiment on matched aircraft rotations. The eventual aircraft assignment is a hindsight assumption. US reporting carriers provide the population. Operational transfer to an Algerian airline requires local validation.

**30.32% of linked late arrivals recovered by the next departure** in March 2025 (21,402 of 70,578). The frozen tree scored .148947 Brier against .154720 for training prevalence. A simple logistic comparator scored slightly better than the selected tree. On 201,683 matched departures, visible inbound delay improved Brier by .000108 over planned rotation context. Minute error showed no clear improvement.

[Read the study](reports/study.md) · [Operations brief](reports/operations.md) · [Model card](reports/model-card.md) · [Research notebook](notebooks/01_study.ipynb)

![Departure risk, linkage and recovery in development](reports/development.png)

## Week 2 team guides

Start with your name. Each guide covers setup, the verified pilot and daily tasks for January 1–7, 2027. The three branches can start independently with the public evidence and synthetic tests. New analyses use development data only. March has already been scored.

| Guide | Assignment | Branch |
|---|---|---|
| [Mohamed Charaf Eddine Deghboudj](docs/guides/01-mohamed.md) | Schedule forecasts and calibration | `week2/schedule` |
| [Wissal Oulem](docs/guides/02-wissal.md) | Aircraft rotations and recovery | `week2/rotations` |
| [Aymen Zahzouh](docs/guides/03-aymen.md) | Reported causes and evidence checks | `week2/causes` |

## Start locally

Use the [Week 1 checkpoint](docs/week1.md) for an isolated January and early-February replication. It requires no March archive and never replaces the original experiment receipts.

Use Conda base with the versions in [requirements.txt](requirements.txt). Run from the repository root.

```powershell
conda run -n base python -m unittest discover -s tests
conda run -n base python tools/notebook.py
```

Synthetic tests and the aggregate notebook require no airline files. See the [reproduction guide](docs/reproduction.md), [input contract](docs/data.md), [feature audit](docs/features.md), [study protocol](docs/protocol.md) and [selection record](docs/selection.md). Download the reporting carrier table from [BTS](https://transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ) for independent study. The historical airport reference must also match. Original data and trained models stay local. Code licensing is pending owner decision.
