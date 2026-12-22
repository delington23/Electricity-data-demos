"""Run one demo or all of them:  python demos/run.py 2   |   python demos/run.py all"""
import subprocess
import sys

from common import ROOT

ORDER = ["01_get_data", "02_validate", "03_compare_releases", "04_insight",
         "05_estimate_missing", "06_sql", "07_map", "08_check_against_official"]

choice = sys.argv[1] if len(sys.argv) > 1 else "all"
extra = sys.argv[2:]                       # for example: --source api
wanted = ORDER if choice == "all" else [n for n in ORDER if n.startswith(f"{int(choice):02d}_")]
if not wanted:
    sys.exit("Choose a demo from 1 to 8, or all")
if ORDER[0] not in wanted:
    wanted = [ORDER[0]] + wanted           # every demo needs the data first
for name in wanted:
    print(f"\n########## {name} ##########", flush=True)
    args = extra if name == ORDER[0] else []
    code = subprocess.run([sys.executable, str(ROOT / "demos" / f"{name}.py"), *args]).returncode
    if code:
        sys.exit(f"{name} stopped. The message above says why.")
