"""Read-only verification using disposable output paths. Run from modelaxis."""
from pathlib import Path
import json, hashlib, subprocess, tempfile, shutil, sys


def read(path):
    return json.loads(Path(path).read_bytes())


def require(ok, label):
    if not ok:
        raise ValueError(label)


def check():
    for manifest in ("frozen", "public-lock", "span-lock"):
        for path, expected in read(f"../runs/{manifest}.json").items():
            path = Path(path.replace(chr(92), "/"))
            require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, path)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for folder in ("runs", "proof", "results"):
            shutil.copytree(Path("..") / folder, root / folder)
        work = root / "modelaxis"
        for folder in ("routing_lab", "benchmarks", "backend/app"):
            shutil.copytree(folder, work / folder, ignore=shutil.ignore_patterns(
                "__pycache__", ".env", ".secrets", ".venv"))
        def run(script, *args):
            return subprocess.run([sys.executable, "routing_lab/" + script, *args],
                                  cwd=work, text=True, capture_output=True, timeout=240)
        expected = read("../runs/summary.json")
        (root / "runs/summary.json").write_text("{}")
        result = run("promote.py")
        require(result.returncode != 0 and "No signature issued" in result.stderr,
                result.stderr)
        actual = read(root / "runs/summary.json")
        for obj in (actual, expected):
            obj.pop("rank_us")
        require(actual == expected, "Score mismatch, check dependency and BLAS versions")
        require(not (root / "approved").exists(), "Unexpected signature")
        print("Reproduced scores and verified rejection")
        fit = run("fit.py")
        require(fit.returncode == 0, fit.stderr)
        a, b = read(work / "routing_lab/research.json"), read("routing_lab/research.json")
        print("Exact refit:", a == b)
        require(a.keys() == b.keys() and a["models"].keys() == b["models"].keys(),
                "Different artifact structure")


if __name__ == "__main__":
    check()
