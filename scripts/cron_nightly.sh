#!/usr/bin/env bash
# One night of the Showdown without Claude Code: download NOAA data, forecast both models,
# grade past forecasts, rewrite page/*.json, commit and push to claude/nightly-data.
# Needs TABPFN_TOKEN in the environment and the setup in NIGHTLY.md (steps 1 and 2).
# Paths can be changed with DOOR01, REPO and VENV.
set -euo pipefail
DOOR01=${DOOR01:-$HOME/will_it_snow_for_the_holidays_2026-}
REPO=${REPO:-$HOME/autofit-snow-fall}
VENV=${VENV:-$HOME/venv}
cd "$DOOR01" && "$VENV/bin/python" src/download.py --config config.yaml
cd "$REPO" && "$VENV/bin/python" scripts/nightly.py --door01 "$DOOR01"
git add results page
# A night with nothing new to forecast changes nothing, so only commit when there is a change.
git diff --cached --quiet || git commit -qm "Nightly run $(date -u +%F)"
git push -q origin claude/nightly-data
