# Reproduce the pilot

Use a fresh project clone and a verified Conda base. The tested Python version is 3.14.6. Compare installed packages with requirements.txt before any installation. Avoid changes to a shared base without the owner's approval. Verify both prefixes locally.

```powershell
conda info --base
conda run -n base python -c "import sys; print(sys.prefix)"
conda run -n base python -m unittest discover -s tests
conda run -n base python tools/notebook.py
```

The clean notebook uses shipped aggregate evidence only. Its runner starts a local base kernel and saves the executed copy under artifacts. No HTTP notebook server is needed. A Windows selector fallback warning is harmless if execution succeeds.

## Development with matching inputs

Follow the [data card](data.md). Code uses LF text for content digests. Verify the project Git working tree and run from its root. Each command must succeed before the next. Use the same interpreter throughout.

```powershell
conda run -n base python -m flightdelay check
conda run -n base python -m flightdelay sample
conda run -n base python -m flightdelay prepare --months 2025-01 2025-02
conda run -n base python -m flightdelay audit --split development
conda run -n base python -m flightdelay rotations --split development
conda run -n base python -m flightdelay causes --split development
conda run -n base python -m flightdelay train --study schedule
conda run -n base python -m flightdelay train --study rotation
```

Check the [locked selection](selection.md) before any reserve access. This implementation reproduces the fixed pilot choices. New model searches require separate chronology. The technical rehearsal uses the calibration fortnight and must never be reported as independent evidence.

```powershell
conda run -n base python -m flightdelay calibrate
conda run -n base python -m flightdelay rehearse
```

## One-time independent replication only

The original project has already used March. Do not run these commands again in that workspace. A clean independent reproduction with authorized matching inputs can score its own frozen copy once. Verify the release source, unchanged inputs and the locally generated model bundle. Never use a downloaded work directory or serialized object.

```powershell
conda run -n base python -m flightdelay freeze
conda run -n base python -m flightdelay evaluate --frozen
conda run -n base python -m flightdelay report
```

The last command can be repeated independently using saved receipts. Each run writes a new local folder under work/runs. A stage pointer is updated after successful completion. Inspect incomplete runs before recovery. Do not erase freeze receipts. A failed evaluation requires documented technical review. Only reviewed aggregate products belong under reports. Byte-identical raw releases and reference mapping are needed for exact population counts. Compare scores to six decimal places on the tested stack, allowing small floating point variation. Do not expect identical timings.

## Review and presentation

Present the decision first, then the eligibility waterfall, chronological validation, matched comparison, recovery bands, cause accounting and failed replay. Finish with the partner evidence required. Future work includes weather issuance, longer sequences, additional periods, clustering, documented network construction and constrained optimization. No deployment or automatic follow-up is scheduled.
