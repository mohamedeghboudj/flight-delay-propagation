# Research workflow

Read the local project master when present, including its live record, before changes. Check Git state and local receipts. Use verified Conda base exclusively. Run `conda run -n base python -m unittest discover -s tests` and review the staged index with `conda run -n base python tools/review.py`.

Raw inputs are immutable. Keep all individual records, models, local instructions and executed notebooks private. January through February 14 is for selection, the second half of February is reserved, March is locked until freeze. Never open a holdout for debugging. Keep the retrospective assignment assumption explicit.
