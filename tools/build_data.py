"""Build site/data.js from the private Winterdeep notes and any other sources (run by hand on KriisPC; CI only deploys).

    python tools/build_data.py [--kb Y:/Claude/Winterdeep] [--check] [--sources FILE] [--out FILE]

Data and display are separate:
- tools/sources.json lists the channels (recording recap, table notes, DM, D&D Beyond ...) and the adapters
  that read sources (tools/wd/adapters/*.py). Adapters return plain records: what they add to (a session or a
  page), from which channel, as markdown.
- This script merges the records (several channels may add to the same session or page), runs every one
  through the same privacy scrub and markdown renderer (tools/wd/render.py), and writes channel-tagged data.
- site/app.js decides how it looks: tabs, channel labels and the channel filter.

The repo is PUBLIC, so the build publishes campaign content only:
- no real names or usernames: players become their characters and the DM is "the DM" (the name list is private,
  in <kb>/.claude/publish_scrub.json);
- no transcripts, quotes, audio or group chat (private channels never leave the build); no "who was present",
  "uncertain/misheard" or source notes;
- it fails if any blocked word survives.
--check builds and validates everything but does not write data.js.
"""
import argparse, datetime, importlib, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from wd import render  # noqa: E402

TOOLS = pathlib.Path(__file__).resolve().parent
OUT = TOOLS.parent / "site" / "data.js"
SCHEMA = 2

ap = argparse.ArgumentParser()
ap.add_argument("--kb", default=r"Y:\Claude\Winterdeep")
ap.add_argument("--check", action="store_true", help="build and validate, but don't write site/data.js")
ap.add_argument("--sources", default=str(TOOLS / "sources.json"), help="channel and adapter list (default tools/sources.json)")
ap.add_argument("--out", default=str(OUT), help="where to write (default site/data.js)")
args = ap.parse_args()
KB = pathlib.Path(args.kb)
CFG = json.loads(pathlib.Path(args.sources).read_text(encoding="utf-8"))
OUT = pathlib.Path(args.out)
CH = {c["id"]: c for c in CFG["channels"]}
RANK = {c["id"]: i for i, c in enumerate(CFG["channels"])}

# ---- 1. read every source ------------------------------------------------
records = []
for a in CFG["adapters"]:
    mod = importlib.import_module("wd.adapters." + a["use"])
    got = mod.load(KB, a)
    for r in got:
        r.setdefault("adapter", a["use"])
    records += got
    print(f"  {a['use']}: {len(got)} records")

# ---- 2. validate ---------------------------------------------------------
meta = {r["id"]: r["value"] for r in records if r["type"] == "meta"}
records = [r for r in records if r["type"] != "meta"]
for r in records:
    where = r.get("src") or r["adapter"]
    if r["channel"] not in CH: sys.exit(f"{where}: unknown channel {r['channel']!r} (add it to tools/sources.json)")
    if r["type"] == "page" and r["id"] not in CFG["pages"]: sys.exit(f"{where}: unknown page {r['id']!r} (pages: {', '.join(CFG['pages'])})")
    if r["type"] not in ("session", "page"): sys.exit(f"{where}: unknown record type {r['type']!r}")
private = [r for r in records if not CH[r["channel"]].get("public")]
records = [r for r in records if CH[r["channel"]].get("public")]

# ---- 3. render through the shared privacy pipeline ----------------------
render.configure(KB, {r["id"] for r in records if r["type"] == "session"})
key = lambda r: (RANK[r["channel"]], r.get("order", 0))


def part(r):
    html = r["html"] if "html" in r else render.md(render.clean(r["md"], keep_head=True))
    p = {"ch": r["channel"], "html": html}
    if r.get("title"): p["title"] = render.scrub(r["title"])
    return p


pages = {}
for r in sorted((r for r in records if r["type"] == "page"), key=key):
    pages.setdefault(r["id"], []).append(part(r))

by_day = {}
for r in records:
    if r["type"] == "session": by_day.setdefault(r["id"], []).append(r)
sessions = []
for d in sorted(by_day, reverse=True):
    rs = sorted(by_day[d], key=key)
    summ = next((r["summary"] for r in rs if r.get("summary")), "")
    summ = render.scrub(summ)
    parts = [part(r) for r in rs if (r.get("md") or "").strip() or r.get("html")]
    sessions.append({
        "d": d, "day": datetime.date.fromisoformat(d).strftime("%a"),
        "full": any(CH[p["ch"]].get("recap") for p in parts), "sum": render.md(summ), "parts": parts,
        "empty": summ.strip("() ").startswith("no notes") or summ.startswith("(one-letter"),
    })

used = {p["ch"] for ps in pages.values() for p in ps} | {p["ch"] for s in sessions for p in s["parts"]}
channels = [{k: c[k] for k in ("id", "label", "desc", "recap") if k in c} for c in CFG["channels"] if c["id"] in used]
data = {"schema": SCHEMA, "asof": meta.get("asof", ""), "channels": channels, "pages": pages, "sessions": sessions}

# ---- 4. privacy gate and write ------------------------------------------
js = "window.WD = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
bad = render.blocked(js)
if bad:
    print("BLOCKED words in output:", bad)
    sys.exit(1)
per_ch = {}
for s in sessions:
    for p in s["parts"]: per_ch[p["ch"]] = per_ch.get(p["ch"], 0) + 1
summary = (f"{len(sessions)} sessions ({sum(s['full'] for s in sessions)} full recaps), {len(pages)} pages; "
           f"session parts by channel: {', '.join(f'{k} {v}' for k, v in sorted(per_ch.items(), key=lambda kv: RANK[kv[0]]))}; "
           f"{len(private)} private records left out")
if args.check:
    print(f"check OK ({len(js) // 1024} KB, not written): {summary}")
else:
    OUT.write_text(js, encoding="utf-8")
    print(f"wrote {OUT} ({len(js) // 1024} KB): {summary}")
