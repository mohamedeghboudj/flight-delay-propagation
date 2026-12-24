# Flight delay and aircraft recovery

How often does a late inbound aircraft recover by its next departure? Can the recorded schedule identify flights worth monitoring an hour before departure?

This project compares schedule forecasts with a separate retrospective experiment on matched aircraft rotations. The eventual aircraft assignment is a hindsight assumption. US reporting carriers provide the population. Operational transfer to an Algerian airline requires local validation.

## Start locally

Use Conda base with the versions in [requirements.txt](requirements.txt). Run from the repository root.

```powershell
conda run -n base python -m unittest discover -s tests
```

Synthetic tests require no airline files. See the [input contract](docs/data.md) and [study protocol](docs/protocol.md). The pilot is under development. No performance claim has been made. Code licensing is pending owner decision.
