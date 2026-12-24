"""Nightly champion vs challenger run.

1. Rebuild the table (scripts/build_table.py): newest known answers, and questions for 7 days ahead.
2. Champion: plain TabPFN-4 fit on every known row of the table, forecasts the questions.
3. Challenger: the latest Autofit session in autofit_sessions/ forecasts the same questions.
4. Append both to results/forecasts.csv; grade every forecast whose target date now has an answer
   (results/graded.csv); then rebuild the page data (scripts/page_data.py).
Use --quote to print the TabPFN credit estimate for tonight and stop.

Credits: the champion is one TabPFN fit. The challenger's `autofit predict` refits every member of
the saved Autofit ensemble on the API (dc28ac has 3 members), so it costs about members x champion.
The script stops before spending anything if usage is above BUDGET_STOP, makes sure the pinned
Autofit is installed before the champion is paid for, and saves the champion's forecasts as soon as
they exist, so a challenger failure never means paying for the champion twice.
"""
import argparse, datetime as dt, json, os, re, shutil, subprocess, sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT)
ap = argparse.ArgumentParser()
ap.add_argument("--door01", default=os.path.expanduser("~/will_it_snow_for_the_holidays_2026-"))
ap.add_argument("--sessions", default="autofit_sessions")
ap.add_argument("--quote", action="store_true")
ap.add_argument("--skip-build", action="store_true")
ap.add_argument("--grade-only", action="store_true", help="grade forecasts already made; no TabPFN or Autofit calls")
ap.add_argument("--ensure-autofit", action="store_true", help="install the pinned Autofit if needed, then stop")
ap.add_argument("--budget-stop", type=float, default=69e6, help="stop if TabPFN usage is above this")
a = ap.parse_args()
# Autofit moved its package into plugins/autofit on Dec 7 (0.1.2), which broke the unpinned install.
# Pin an exact commit: a saved model only loads with the same Autofit `core` source (its hash is
# recorded as "0.1.2+<hash>" in the session's model_versions.json), and the v0.1.2 tag and main
# both differ from the build that made session 321056 (Dec 9). 945cab6 has core hash f0d905541551.
AUTOFIT_VERSION = "0.1.2"
AUTOFIT_COMMIT = "945cab687cbb5a7695910a1b8d4dfff729b8d8f4"
AUTOFIT_CORE_HASH = "f0d905541551"
AUTOFIT_SPEC = f"autofit @ git+https://github.com/PriorLabs/autofit@{AUTOFIT_COMMIT}#subdirectory=plugins/autofit"


def autofit_version():
    """Installed Autofit version from `uv tool list` (the CLI has no --version), or None."""
    if not shutil.which("autofit"):
        return None
    r = subprocess.run(["uv", "tool", "list"], capture_output=True, text=True)
    m = re.search(r"^autofit v(\S+)", r.stdout, re.M)
    return m.group(1) if m else "unknown"


def autofit_core_hash():
    """The installed Autofit's `core` source hash, computed the way Autofit records it, or None."""
    import glob, hashlib
    hits = glob.glob(str(Path.home() / ".local/share/uv/tools/autofit/lib/python*/site-packages/autofit/core"))
    if not hits:
        return None
    package, digest = Path(hits[0]), hashlib.sha256()
    for path in sorted(package.rglob("*.py")):
        digest.update(str(path.relative_to(package)).encode()); digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def ensure_autofit():
    """Install the pinned Autofit if it is missing or a different build. Returns its path."""
    have = autofit_version()
    if have != AUTOFIT_VERSION or autofit_core_hash() != AUTOFIT_CORE_HASH:
        print(f"autofit {have or 'missing'}: installing {AUTOFIT_VERSION}")
        subprocess.run(["uv", "tool", "install", "-q", "--force", "--exclude-newer", "2 days", AUTOFIT_SPEC], check=True)
        os.environ["PATH"] = str(Path.home() / ".local" / "bin") + os.pathsep + os.environ["PATH"]
        have = autofit_version()
        if have != AUTOFIT_VERSION or autofit_core_hash() != AUTOFIT_CORE_HASH:
            sys.exit(f"autofit install failed (found {have}); challenger can't run, stopping before any spend")
    return shutil.which("autofit")


def grade(done):
    """Grade every forecast whose day now has an answer, then rebuild the page data. No TabPFN calls."""
    oc = pd.read_csv("data/outcomes.csv"); oc["target_date"] = oc.t.astype(str).str[:10]
    g = done.merge(oc[["ID", "target_date", "y_snow"]], on=["ID", "target_date"])
    g = g[g.y_snow.notna()]
    g.to_csv("results/graded.csv", index=False)
    print(f"graded rows: {len(g):,} over {g.target_date.nunique()} target dates")
    subprocess.run([py, "scripts/page_data.py"], check=True, env={**os.environ, "DOOR01": a.door01})
    subprocess.run([py, "scripts/grade_christmas.py"], check=False)   # the sealed Dec 24-25 forecasts; never blocks the night


def usage():
    import tabpfn_client as tc
    m = re.search(r"used (\d+)", str(tc.get_api_usage()))
    return int(m.group(1)) if m else None


def ensemble_members(session_dir):
    """Number of TabPFN fits one `autofit predict` makes for this session (members of the final model)."""
    for fm in sorted(Path(session_dir).glob("work/experiments_*/final_model.json")):
        w = json.loads(fm.read_text()).get("weights") or {}
        return max(1, sum(1 for v in w.values() if v))
    return 1
os.environ.setdefault("TABPFN_TOKEN", os.environ.get("TABPFN_ACCESS_TOKEN", ""))
py = sys.executable
if a.ensure_autofit:
    print("autofit ready:", ensure_autofit(), AUTOFIT_VERSION); sys.exit()
if not a.skip_build:
    subprocess.run([py, "scripts/build_table.py", "--door01", a.door01], check=True)
if a.grade_only:
    grade(pd.read_csv("results/forecasts.csv")); sys.exit()
tab = pd.read_csv("data/autofit_train.csv"); q = pd.read_csv("data/questions.csv")
feats = [c for c in tab.columns if c not in ("fold", "y_snow")]
from tabpfn_client import TabPFNClassifier
from tabpfn_client.cost import estimate_cost
cost = float(estimate_cost(tab[feats].astype("float32"), q[feats].astype("float32"), model_version="v4").estimated_cost)
sroot = Path(a.sessions)
sessions = sorted([d for d in sroot.iterdir() if d.is_dir()], key=lambda d: d.stat().st_mtime) if sroot.exists() else []
latest = Path("results/autofit_latest.txt").read_text().strip() if Path("results/autofit_latest.txt").exists() else (sessions[-1].name if sessions else "")
members = ensemble_members(sroot / latest) if latest else 0
print(f"quote: champion {cost:,.0f} credits; challenger ~{members * cost:,.0f} ({members} Autofit members x champion); "
      f"total ~{(1 + members) * cost:,.0f}")
if a.quote: sys.exit()
used0 = usage()
print(f"TabPFN usage before tonight: {used0:,}" if used0 is not None else "TabPFN usage: unknown")
if used0 is not None and used0 > a.budget_stop:
    sys.exit(f"usage {used0:,} is above the stop line {a.budget_stop:,.0f}: spending nothing tonight")
autofit_exe = ensure_autofit() if latest else None
target = str(q.t.iloc[0])[:10]
issue = (dt.date.fromisoformat(target) - dt.timedelta(days=7)).isoformat()
fc_path = Path("results/forecasts.csv")
done = pd.read_csv(fc_path) if fc_path.exists() else pd.DataFrame(columns=["issue_date", "target_date", "ID", "model", "p", "session"])
if not ((done.target_date == target) & (done.model == "tabpfn4")).any():
    m = TabPFNClassifier(random_state=0); m.fit(tab[feats].astype("float32"), tab.y_snow)
    p = m.predict_proba(q[feats].astype("float32"))[:, 1]
    done = pd.concat([done, pd.DataFrame({"issue_date": issue, "target_date": target, "ID": q.ID, "model": "tabpfn4", "p": p, "session": ""})], ignore_index=True)
    done.to_csv(fc_path, index=False)   # saved now: a challenger failure must not cost a second champion fit
    used1 = usage()
    print(f"champion done: {used1 - used0:,} credits" if None not in (used0, used1) else "champion done")
if latest and not ((done.target_date == target) & (done.model == "autofit")).any():
    import gzip, shutil, tempfile
    root = Path(tempfile.mkdtemp(prefix="autofit_sessions_")); sd = root / latest
    shutil.copytree(sroot / latest, sd)
    gz = sd / "train.pkl.gz"
    if gz.exists() and not (sd / "train.pkl").exists():
        with gzip.open(gz) as fi, open(sd / "train.pkl", "wb") as fo: shutil.copyfileobj(fi, fo)
    inp = Path("data/questions.features.csv"); q.drop(columns=["ID", "t"]).to_csv(inp, index=False)
    out = Path("data/questions.autofit.csv")
    used1 = usage()
    subprocess.run([autofit_exe, "predict", str(inp), "--session-root", str(root), "-s", latest, "-o", str(out)], check=True)
    pr = pd.read_csv(out)
    done = pd.concat([done, pd.DataFrame({"issue_date": issue, "target_date": target, "ID": q.ID, "model": "autofit", "p": pr["proba_1"].values, "session": latest})], ignore_index=True)
    done.to_csv(fc_path, index=False)
    used2 = usage()
    print(f"challenger done with session {latest}: {used2 - used1:,} credits" if None not in (used1, used2) else f"challenger done with session {latest}")
elif not latest:
    print("no Autofit session yet: challenger skipped tonight")
used3 = usage()
if None not in (used0, used3):
    print(f"credits tonight: {used3 - used0:,}; usage now {used3:,}")
grade(done)
