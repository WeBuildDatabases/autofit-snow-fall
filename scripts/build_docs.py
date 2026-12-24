"""Build the public GitHub Pages copy of the showdown page: page/index.html -> docs/index.html.

page/index.html is written for the claude.ai dashboard host, which supplies the `dash` runtime, d3,
the theme's CSS variables and uploaded assets (/_blob/...). This script wraps the same markup and
drawing code in a standalone document:
  - a small `dash` stand-in that loads the data files and runs the page's draw callbacks,
  - d3 v7 (vendored in docs/vendor/, ISC licence), the Caslon fonts and the cover picture,
  - masthead links for this entry only, and a footer link to this repository,
  - default values for the theme variables the page uses.

The page reads its data live from the `claude/nightly-data` branch (where the nightly run commits
page/*.json), so the public page is current without any change to the nightly job. docs/data/ holds a
snapshot used only if that fetch fails. Run from the repo root:  python scripts/build_docs.py
"""
import re, shutil, subprocess
from pathlib import Path

SRC, OUT = Path("page/index.html"), Path("docs")
REPO = "WeBuildDatabases/autofit-snow-fall"
LIVE = f"https://raw.githubusercontent.com/{REPO}/claude/nightly-data/page/"
DATA = ("scoreboard", "cities", "autofit_log", "christmas")
# The Christmas Eve forecasts and the two-exam study are final, so these load from docs/data/ only.
FIXED = ("cities_eve", "eve_map", "borders", "exams")
FONTS = {"11d55afadca61814d0067d9d34839df8": "fonts/caslon-regular.woff2",
         "1b200cff84c1287d12149bdae9a9ff20": "fonts/caslon-bold.woff2",
         "a2e18308a2a2dd124c0e44908bf7259d": "fonts/caslon-italic.woff2",
         "685d30b4d31c1a4e8b048de954d5f571": "winter.webp"}
FOOTER = "Winter Almanac &nbsp; / &nbsp; Advent of TabPFN · December 2026"

THEME = """:root{--font-anthropic-sans:"Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;
--font-anthropic-serif:"Libre Caslon Text",Georgia,serif;--color-fg:#18382f;--color-fg-muted:#536762;--color-bg:#fff;
--color-panel:#f4f7f4;--color-border-line:#d6ded7;--color-warn:#a32b29;--cds-font-size-caption:14px;--cds-font-size-body:16px;
--cds-font-size-heading:20px;--cds-font-size-title:34px;--cds-font-weight-medium:600;--cds-gap-xs:6px;--cds-gap-sm:10px;
--cds-gap-md:20px;--cds-gap-xl:32px;--cds-pad-xs:4px;--cds-pad-sm:8px;--cds-pad-md:12px;--cds-pad-lg:16px;--cds-radius:8px;
--cds-text-secondary:#536762;--cds-chart-muted:#c9d2ce;--cds-surface-popover:#fff;--cds-border:#d6ded7;
--cds-shadow-popover:0 2px 10px rgba(0,0,0,.14)}
html,body{margin:0;background:#fffefa}
.sn-live{font-size:13px;color:#536762;margin:0 0 4px}"""

SHIM = """<script>
// Stand-in for the dashboard host's `dash` runtime: load the data, then run every draw callback.
const LIVE = %r, FIXED = %r, DATA = %r;
const dash = (() => {
  const store = {}, calcs = {}, draws = [], hooks = [];
  DATA.forEach(id => store[id] = { status: 'loading', data: [] });
  const get = id => calcs[id] ? (() => { const c = calcs[id], ins = c.inputs.map(i => store[i]);
      return ins.every(d => d.status === 'ok') ? { status: 'ok', data: c.fn(...ins.map(d => d.data)) } : { status: ins.some(d => d.status === 'error') ? 'error' : 'loading', data: [] }; })()
    : (store[id] || { status: 'error', data: [] });
  const render = () => { draws.forEach(([name, fn]) => document.querySelectorAll(`[data-draw="${name}"]`).forEach(el => { try { fn(el); } catch (e) { console.error(name, e); } }));
    hooks.forEach(fn => fn()); };
  const load = async id => { for (const url of FIXED.includes(id) ? ['data/' + id + '.json'] : [LIVE + id + '.json', 'data/' + id + '.json']) {
      try { const r = await fetch(url, { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status); const j = await r.json(); store[id] = { status: 'ok', data: j.rows || [] }; return; } catch (e) { console.warn('data', url, e); } }
    store[id] = { status: 'error', data: [] }; };
  window.addEventListener('DOMContentLoaded', () => { render(); Promise.all(DATA.map(load)).then(() => { document.querySelectorAll('.dash-skeleton').forEach(e => e.classList.remove('dash-skeleton')); render(); }); });
  let t; window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(render, 150); });
  return { data: get, calc: (id, c) => { calcs[id] = c; }, draw: (name, fn) => draws.push([name, fn]), redraw: render, onData: fn => hooks.push(fn),
    setLink: name => history.replaceState(null, '', '#' + name), colors: ['#1d604e', '#a32b29', '#8c9996'] };
})();
</script>
""" % (LIVE, list(FIXED), list(DATA + FIXED))


def main():
    html = SRC.read_text()
    for blob, path in FONTS.items():
        html = html.replace(f"/_blob/{blob}", path)
    assert "/_blob/" not in html, "page uses an upload this script doesn't know about"
    # Masthead: links for this entry only; footer: this repository.
    nav = ('<nav class="links" aria-label="This entry"><a href="#" aria-current="page">Door 03 · Snow Showdown</a>'
           '<a href="reports/bd7f26.html">Autofit\'s report</a>'
           f'<a href="https://github.com/{REPO}">Code and README</a></nav>')
    html, n = re.subn(r'<nav class="links"[^>]*>.*?</nav>', nav, html, count=1, flags=re.S)
    assert n == 1, "masthead links not found"
    assert FOOTER in html, "footer not found"
    html = html.replace(FOOTER, FOOTER + f' &nbsp; / &nbsp; <a href="https://github.com/{REPO}" style="color:inherit">Code and data on GitHub</a>', 1)
    html = re.sub(r'<meta name="dash-[^>]*>\n?', "", html)
    html = html.replace("<style>", "<style>\n" + THEME + "\n", 1)
    html = html.replace('<h2 class="sn-h" id="scoreboard">',
        '<p class="sn-live">Forecasts ended Dec 21. Grading runs nightly through Dec 29. '
        f'Code and data: <a href="https://github.com/{REPO}">github.com/{REPO}</a>.</p>\n  <h2 class="sn-h" id="scoreboard">', 1)
    page = ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<title>Snow Showdown | Winter Almanac</title>\n"
            "<meta name=\"description\" content=\"Two AI forecasters, plain TabPFN-4 and Autofit, forecast snow on the ground a week ahead at US and Canadian weather stations, graded against what happened.\">\n"
            "<script src=\"vendor/d3.v7.min.js\"></script>\n" + SHIM + "</head>\n<body>\n" + html + "\n</body>\n</html>\n")
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(page)
    shutil.copy("page/winter.webp", OUT / "winter.webp")
    (OUT / ".nojekyll").write_text("")
    # Fallback data snapshot: the newest page data on the nightly branch, else whatever is in page/.
    for id in DATA:
        try:
            txt = subprocess.run(["git", "show", f"origin/claude/nightly-data:page/{id}.json"], capture_output=True, text=True, check=True).stdout
        except subprocess.CalledProcessError:
            txt = Path(f"page/{id}.json").read_text()
        (OUT / "data" / f"{id}.json").write_text(txt)
    for id in FIXED:
        shutil.copy(f"page/{id}.json", OUT / "data" / f"{id}.json")
    print("wrote", OUT / "index.html")


if __name__ == "__main__":
    main()
