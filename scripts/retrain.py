"""One command, no Claude Code window: set the exam, let Autofit work, and decide whether its model goes live.

    python scripts/retrain.py --asof 2026-12-14        # the newest full day of NOAA reports
    python scripts/retrain.py --session <id>           # only judge and file a session that has already finished

  1. build_rehearsal.py writes the table: six past winters to be tested on, plus this winter so far.
  2. `autofit start` and `autofit wait` run the session (TabPFN and Anthropic keys come from the environment).
  3. decide.py compares Autofit's final model with plain TabPFN on that exam.
  4. PROMOTE: the session is saved and results/autofit_latest.txt points the nightly job at it.
     KEEP PLAIN: nothing changes, and the nightly job goes on with what it had.
Every verdict is added to results/promotions.jsonl. Exit code: 0 promoted, 3 kept, 1 the session failed.
"""
import argparse, datetime as dt, gzip, json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT); sys.path.insert(0, str(ROOT / "scripts"))
ap = argparse.ArgumentParser()
ap.add_argument("--asof"); ap.add_argument("--session")
ap.add_argument("--door01", default=os.path.expanduser("~/will_it_snow_for_the_holidays_2026-"))
ap.add_argument("--root", default=os.environ.get("AUTOFIT_SESSION_ROOT", os.path.expanduser("~/.autofit/sessions")))
ap.add_argument("--max-iterations", default="10"); ap.add_argument("--max-cost", default="5")
a = ap.parse_args()
if not (a.asof or a.session): ap.error("give --asof or --session")
os.environ.setdefault("TABPFN_TOKEN", os.environ.get("TABPFN_ACCESS_TOKEN", ""))
CONTEXT = ("Each row is a weather station on a target date; y_snow = 1 if >= 25 mm of snow is on the ground. Features use only "
           "data up to 7 days before. Folds are given and copy the real job: validation is one or two weeks ahead, in six past winters, "
           "whose early weeks are in training; never change them. this_winter = 1 marks those winters and the current one. A clue built "
           "from training answers on the same dates looks better in training than it will a week later.")


def autofit(*args):
    r = subprocess.run(["autofit", *args, "--json", "--session-root", a.root], capture_output=True, text=True)
    if r.returncode: sys.exit(f"autofit {args[0]} failed: {(r.stderr or r.stdout).strip()[-600:]}")
    return json.loads(r.stdout)


def finish(sid, verdict, why, code, **more):
    row = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "session": sid, "verdict": verdict, "why": why, **more}
    with open("results/promotions.jsonl", "a") as f: f.write(json.dumps(row) + "\n")
    print(f"{sid}: {verdict.upper()}. {why[0].upper() + why[1:]}."); sys.exit(code)


sid = a.session
if not sid:
    subprocess.run([sys.executable, "scripts/build_rehearsal.py", "--door01", a.door01, "--asof", a.asof], check=True)
    before = {p.name for p in Path(a.root).glob("*")}
    autofit("start", "data/rehearsal_train.csv", "--target", "y_snow", "--metric", "log_loss", "--drop", "winter",
            "--max-iterations", a.max_iterations, "--max-cost", a.max_cost, "--audience", "beginner", "--context", CONTEXT)
    sid = next(iter({p.name for p in Path(a.root).glob("*") if (p / "session.json").exists()} - before))
    print("Autofit session", sid, flush=True)
    autofit("wait", "-s", sid, "--every", "0", "--timeout", "3000")
folder = Path(a.root) / sid; state = json.loads((folder / "session.json").read_text())
if state["state"] != "fitted":
    finish(sid, "keep plain", f"the session did not finish ({state['state']}: {str(state.get('last_error') or 'no message')[:200]})", 1)

exp = next((folder / "work").glob("experiments_*"))
tab, keys = pd.read_csv("data/rehearsal_train.csv"), pd.read_csv("data/rehearsal_keys.csv"); v = tab.fold == 0
exam = keys[v][["ID", "t"]].assign(lat=tab[v].lat, lon=tab[v].lon, y=tab[v].y_snow)
for col, f in [("plain", exp / "001_baseline/oof_probas.npy"), ("autofit", exp / "best_ensemble_oof_probas.npy")]:
    p = np.load(f).reshape(-1, 2)[:, 1]
    if len(p) != len(exam): sys.exit(f"session {sid} was not run on the current data/rehearsal_train.csv")
    exam[col] = p.round(5)
exam.to_csv(f"rehearsal/exam_{sid}.csv.gz", index=False)
from decide import judge
r = judge(sid)
if r["verdict"] == "promote":
    dst = Path("autofit_sessions") / sid
    shutil.copytree(folder, dst, ignore=shutil.ignore_patterns("host.sock", "host.lock", "train.csv", "tmp"), dirs_exist_ok=True)
    if (dst / "train.pkl").exists():
        with open(dst / "train.pkl", "rb") as i, gzip.open(dst / "train.pkl.gz", "wb") as o: shutil.copyfileobj(i, o)
        (dst / "train.pkl").unlink()
    Path("results/autofit_latest.txt").write_text(sid + "\n")
finish(sid, r["verdict"], r["why"], 0 if r["verdict"] == "promote" else 3, log_loss=r["practice"]["log_loss"])
