"""Generate both starters from source, then verify them as separate workspaces."""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
BLOOD = pathlib.Path(shutil.which(os.environ.get("BLOOD", "blood"))).absolute()
CLI = ROOT / "bin/caramel"


def check_project(target, persistent):
    args = [CLI, "new", target]
    if persistent:
        args.append("--persistent")
    subprocess.run(args, cwd=ROOT, check=True)
    package = "service" if persistent else "example"
    assert (target / package / "main.blood").is_file()
    assert {p.name for p in target.iterdir() if p.is_dir()} == {package, "caramel"}
    assert not list(target.rglob("*.db")) and not list(target.rglob(".env"))
    assert not (target / ".blood").exists()
    marker = target / "README.md"
    marker.write_text("untouched")
    occupied = subprocess.run(args, cwd=ROOT, capture_output=True)
    assert occupied.returncode != 0 and marker.read_text() == "untouched"
    subprocess.run([BLOOD, "check"], cwd=target, check=True)
    subprocess.run([BLOOD, "test"], cwd=target, check=True)


def main():
    with tempfile.TemporaryDirectory() as temp:
        help_result = subprocess.run([CLI, "new", "--help"], cwd=temp, capture_output=True)
        invalid = subprocess.run([CLI, "new", "--persistent"], cwd=temp, capture_output=True)
        assert help_result.returncode == 0 and invalid.returncode == 2
        assert not list(pathlib.Path(temp).iterdir())
        for name, persistent in (("tasks", False), ("notes", True)):
            check_project(pathlib.Path(temp) / name, persistent)
    for name in ("tasks", "service"):
        raw = subprocess.check_output([ROOT / "bin" / name, "--openapi"], cwd=ROOT, timeout=5)
        spec = json.loads(raw)
        assert spec["openapi"] == "3.1.0" and spec["paths"]
        assert ("security" in spec) == (name == "service")
    print("Both generated workspaces checked and both release schemas exported")


if __name__ == "__main__":
    main()
