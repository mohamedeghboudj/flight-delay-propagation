"""Execute in a dedicated local base kernel with a clean working state."""
import json
import os
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

base = Path(os.environ["CONDA_PREFIX"]).resolve()
assert Path(sys.prefix).resolve() == base and os.environ["CONDA_DEFAULT_ENV"] == "base"
os.environ["PILOT_BASE"] = str(base)
os.environ["JUPYTER_PATH"] = str(Path(".local/jupyter").resolve())
spec = Path(".local/jupyter/kernels/pilot")
spec.mkdir(parents=True, exist_ok=True)
(spec / "kernel.json").write_text(json.dumps(dict(
    argv=[sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
    display_name="Pilot base", language="python")))
nb = nbformat.read("notebooks/01_study.ipynb", as_version=4)
NotebookClient(nb, kernel_name="pilot", timeout=120).execute()
Path("artifacts").mkdir(exist_ok=True)
nbformat.write(nb, "artifacts/executed.ipynb")
print("Fresh base kernel passed")
