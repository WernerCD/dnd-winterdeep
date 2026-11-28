"""Drop-in feed files: add a source or a channel without writing code.

Put markdown files anywhere under <kb>/<path> (default <kb>/feeds/), each starting with a small header:

    ---
    channel: dm                  # an id from tools/sources.json
    target: session 2026-11-19   # or: page npcs   (pages are listed in tools/sources.json)
    title: Savra's map           # optional heading above this part
    summary: One line ...        # optional, sessions only
    order: 0                     # optional, sorts parts within one channel
    ---
    The markdown body, in the notes' own dialect.

A feed can extend an existing session or page with another channel, or create a session that has no other
notes yet. It goes through the same privacy scrub and blocked-word check as everything else.
"""
import re

HEAD = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)


def load(kb, opts):
    root = kb / opts.get("path", "feeds")
    out = []
    for f in sorted(root.rglob("*.md")) if root.is_dir() else []:
        if f.name.lower() == "readme.md": continue
        t = f.read_text(encoding="utf-8-sig")
        m = HEAD.match(t)
        if not m: raise SystemExit(f"feed {f}: needs a --- header with channel and target")
        meta = dict((k.strip().lower(), v.split(" #")[0].strip()) for k, v in (l.split(":", 1) for l in m.group(1).splitlines() if ":" in l))
        kind, _, ident = meta.get("target", "").partition(" ")
        if kind not in ("session", "page") or not ident:
            raise SystemExit(f"feed {f}: target must be 'session YYYY-MM-DD' or 'page <name>'")
        if kind == "session" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ident):
            raise SystemExit(f"feed {f}: session target needs a date, YYYY-MM-DD")
        rec = {"type": kind, "id": ident.strip(), "channel": meta.get("channel", ""), "md": t[m.end():],
               "order": int(meta.get("order", 0) or 0), "src": str(f.relative_to(root))}
        if meta.get("title"): rec["title"] = meta["title"]
        if meta.get("summary") and kind == "session": rec["summary"] = meta["summary"]
        out.append(rec)
    return out
