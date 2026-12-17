"""Winterdeep site check -- CI runs it before every deploy, so a broken page or a privacy slip never goes live.

    python tools/check_site.py

Pages (index, changes, 404): lang, one <h1>, a title, the hub bar, footer and theme script, the update
notice (not on 404), and every local src/href exists (404 uses absolute /dnd-winterdeep/ paths).
Data (site/data.js, built locally by tools/build_data.py from the private notes, so CI can't rebuild it):
  - first line says it is generated; window.WD parses, schema 2
  - only public channels from tools/sources.json, and no part tagged with a private one (e.g. chat)
  - every part's channel is listed, every session has a date, and no raw markdown links or file paths leak
Exit code 1 on any failure.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
errors = []
err = errors.append

# ---- pages -----------------------------------------------------------------
for name in ("index.html", "changes.html", "404.html"):
    f = SITE / name
    if not f.exists(): err(f"missing site/{name}"); continue
    s = f.read_text(encoding="utf-8")
    if not re.search(r"<html[^>]*\blang=", s): err(f"{name}: no <html lang>")
    if s.count("<h1") != 1: err(f"{name}: needs exactly one <h1>")
    if not re.search(r"<title>[^<]+</title>", s): err(f"{name}: no <title>")
    if name != "404.html" and 'name="description"' not in s: err(f"{name}: no meta description")
    for need in ('class="wrap hub-bar"', 'class="site-footer"', "localStorage.getItem('dnd.theme')", "theme.js?v=dev"):
        if need not in s: err(f"{name}: missing {need}")
    if 'data-site="dnd-winterdeep"' not in s: err(f"{name}: <html> has no data-site=\"dnd-winterdeep\" (STYLE 6m)")
    if name != "404.html" and "version.js?v=dev" not in s: err(f"{name}: missing the update notice (version.js)")
    for ref in re.findall(r'(?:src|href)="([^"#:]+?)(?:\?[^"]*)?"', s):
        if ref.startswith("//"): continue
        path = ref[len("/dnd-winterdeep/"):] if ref.startswith("/dnd-winterdeep/") else ref
        if ref.startswith("/") and not ref.startswith("/dnd-winterdeep/"): err(f"{name}: absolute link outside the site: {ref}"); continue
        if name == "404.html" and not ref.startswith("/"): err(f"{name}: relative link {ref} (404 is served at any depth; use /dnd-winterdeep/...)")
        if path in ("", "./"): continue
        if not (SITE / path).exists(): err(f"{name}: links missing file {ref}")

# ---- data ------------------------------------------------------------------
dj = (SITE / "data.js").read_text(encoding="utf-8")
first = dj.split("\n", 1)[0].lower()
if "generated" not in first or "do not edit" not in first: err("data.js: first line must say it is generated -- do not edit")
m = re.search(r"window\.WD\s*=\s*(\{.*\});?\s*$", dj, re.S)
wd = None
try: wd = json.loads(m.group(1)) if m else None
except ValueError as e: err(f"data.js: window.WD is not valid JSON ({e})")
if wd is None: err("data.js: no window.WD")
else:
    src = json.loads((ROOT / "tools/sources.json").read_text(encoding="utf-8"))
    private = {c["id"] for c in src["channels"] if c.get("public") is False}
    public = {c["id"] for c in src["channels"] if c.get("public") is not False}
    if wd.get("schema") != 2: err(f"data.js: schema {wd.get('schema')} (app.js reads 2)")
    listed = {c["id"] for c in wd.get("channels", [])}
    if listed & private: err(f"data.js: lists private channel(s) {sorted(listed & private)}")
    if listed - public: err(f"data.js: channel(s) not in sources.json {sorted(listed - public)}")
    parts = [p for ps in wd.get("pages", {}).values() for p in ps] + [p for s in wd.get("sessions", []) for p in s.get("parts", [])]
    for p in parts:
        ch = p.get("ch")
        if ch in private: err(f"data.js: a part is tagged with private channel {ch!r}")
        elif ch not in listed: err(f"data.js: a part uses unlisted channel {ch!r}")
    for s in wd.get("sessions", []):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s.get("d", ""))): err(f"data.js: session with bad date {s.get('d')!r}")
    html = " ".join(p.get("html", "") for p in parts)
    for bad, why in ((r"\]\((?!https?:)[^)]+\.md\)", "an unrendered markdown link to a notes file"),
                     (r"\b[A-Z]:\\[A-Za-z]", "a Windows file path"), (r"/share/|/home/|\\Users\\", "a local file path"),
                     (r"\[[\s,;]*\]", "an empty citation like [, ] (left by removed timestamps)"),
                     (r"<th>Timestamps?</th>", "an empty Timestamp column (render.py drops it)"),
                     (r"\[(?:PH|TX|ON) \d", "an unrendered citation (render.py's cite() must handle it)")):
        if re.search(bad, html): err(f"data.js: contains {why}")
    # "Maps at the table" describes the game-night photos; the photos themselves never go public (people at the table, the DM's art)
    maps = " ".join(p.get("html", "") for p in wd.get("pages", {}).get("maps", []))
    if not maps: err("data.js: no 'maps' page (world/maps.md, shown on the Places tab)")
    if re.search(r"<img|\.(?:jpe?g|heic|png|webp)\b", maps, re.I): err("data.js: the maps page links a photo; photos stay private")
    if not errors: note = f"{len(wd.get('sessions', []))} sessions, {len(parts)} parts, channels {', '.join(sorted(listed))}"

# custom-items.json: the campaign's homebrew items as public data (generated by the KB's tools/custom_items.py)
ci = SITE / "custom-items.json"
try:
    cj = json.loads(ci.read_text(encoding="utf-8"))
    its = cj.get("items", [])
    if not its: err("custom-items.json has no items")
    if len({i.get("id") for i in its}) != len(its): err("custom-items.json has duplicate ids")
    for i in its:
        if not (i.get("name") and i.get("summary")): err(f"custom-items.json: {i.get('id')} lacks name or summary")
except FileNotFoundError:
    err("site/custom-items.json is missing (run the KB's tools/custom_items.py)")
except ValueError as e:
    err(f"custom-items.json is not valid JSON: {e}")

if errors:
    print("\n".join("FAIL " + e for e in errors)); sys.exit(1)
print(f"check_site OK ({note})")
