"""Recompute frozen reports in isolation. Keep raw evidence untouched."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

def verify():
    with TemporaryDirectory() as d:
        work=Path(d)/"modelaxis"
        for name in ("routing_lab","backend/app","benchmarks","../runs"):
            shutil.copytree(name,work/name,ignore=shutil.ignore_patterns("__pycache__",".env",".secrets"))
        def run(*args):
            subprocess.run([sys.executable,*args],cwd=work,check=True)
        for script,name in (("compare","comparison"),("study","outcomes")):
            path=Path("../runs",name+".json")
            old=json.loads(path.read_bytes())
            (work/path).write_text("{}")
            run("routing_lab/"+script+".py","score")
            new=json.loads((work/path).read_bytes())
            for rec in (old,new):rec.pop("rank_us")
            if new!=old:raise ValueError(name+" mismatch")
            print("Reproduced",name)
        run("routing_lab/release_gate.py")
        path=Path("backend/app/approved.json")
        if (work/path).read_bytes()!=path.read_bytes():raise ValueError("Profile mismatch")
        print("Reproduced approved registry")

if __name__=="__main__":
    verify()
