"""Local review of the exact staged tree before commit."""
import json
import posixpath
import re
import subprocess
from pathlib import PurePosixPath


def git(*args):
    return subprocess.check_output(["git", *args])


paths = set(git("ls-files", "-z").decode().split("\0")) - {""}
for name in sorted(paths):
    p = PurePosixPath(name)
    if name in {"reports/development.png", "reports/reliability.png", "reports/week2-causes.png",
                "reports/week2-inbound.png", "reports/week2-calibration.png", "reports/week2-selection.png"}:
        from io import BytesIO
        from PIL import Image
        pic = git("show", ":" + name)
        assert len(pic) < 1_000_000 and git("ls-files","-s","--",name).startswith(b"100")
        with Image.open(BytesIO(pic)) as image:
            assert image.format == "PNG" and set(image.info) <= {"Software","dpi"}
            software = "Flight delay pilot"
            if name in {"reports/week2-calibration.png", "reports/week2-selection.png"}:
                software = "Matplotlib version3.11.0, https://matplotlib.org/"
            assert image.info["Software"] == software
            image.verify()
        continue
    assert p.suffix in {".py", ".md", ".yml", ".json", ".ipynb"} or name in {
        ".gitignore", ".gitattributes", "requirements.txt"
    }, name
    assert subprocess.run(["git", "check-ignore", "--no-index", "-q", "--", name]).returncode == 1, name
    assert git("ls-files", "-s", "--", name).startswith(b"100"), name
    raw = git("show", ":" + name)
    assert len(raw) < 1_000_000 and b"\0" not in raw, name
    s = raw.decode("utf8")
    assert not re.search(r"(?i)[a-z]:[\\/](users|ensia)|gh[pousr]_[a-z0-9]{20}|github_pat_[\w]{30}|-----BEGIN [A-Z ]*PRIVATE KEY", s), name
    if name.endswith(".ipynb"):
        for cell in json.loads(s)["cells"]:
            assert not cell.get("outputs") and cell.get("execution_count") is None and not cell.get("attachments")
    if name.endswith(".md"):
        for link in re.findall(r"\]\(([^)]+)\)", s):
            if not link.startswith(("https://", "#")):
                target = posixpath.normpath(str(p.parent / link.split("#")[0]))
                assert target in paths, (name, link)
for role in ("AUTHOR", "COMMITTER"):
    assert b"@users.noreply.github.com>" in git("var", f"GIT_{role}_IDENT")
print(len(paths), "public files checked")
