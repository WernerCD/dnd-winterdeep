"""The private Winterdeep notes (<kb>): STATE.md, party/roster.md, world/*.md, world/map.svg and sessions/*.md.

A session file mixes channels: the recording recap (## Summary, ## Events ...), the table notes
(## Notes (..., OneNote) and the ## <date> headings under it) and the group chat (## Group chat that day,
private). Each becomes its own record, so the site can show and filter them separately.
"""
import re

from ..render import sections

RECAP = re.compile(r"^(summary|events|npcs|places|loot|quests|character notes|quotes|uncertain|conflicts)", re.I)
NOTES = re.compile(r"^notes\b.*onenote", re.I)
CHAT = re.compile(r"^group chat", re.I)
WORLD = ("overview", "diary", "legend", "factions", "npcs", "places", "maps", "items", "lore")


def load(kb, opts):
    read = lambda p: (kb / p).read_text(encoding="utf-8")
    out = []

    # ---- STATE: the "Now" tab, the timeline and the as-of date
    state = read("STATE.md")
    now = []
    for title, body in sections(state):
        if title.lower().startswith(("where the party", "party", "active quests", "resolved recently")):
            body = "\n".join(l for l in body.splitlines() if not re.search(r"\*\*DM:\*\*", l))
            now.append(f"## {title}\n{body}")
        if title.lower().startswith("timeline"):
            out.append({"type": "page", "id": "timeline", "channel": "kb", "md": body})
    out.append({"type": "page", "id": "now", "channel": "kb", "md": "\n".join(now)})
    out.append({"type": "meta", "id": "asof", "value": re.search(r"As of \*\*(.+?)\*\*", state).group(1)})

    # ---- party roster
    roster = read("party/roster.md")
    rows = []
    first_table = roster.split("\n## ", 1)[0]                # the active party only; later tables are their own sections
    for r in re.findall(r"^\| (?!Character|---)(.+)\|$", first_table, re.M):
        c = [x.strip() for x in r.split("|")]
        rows.append("| " + " | ".join(c[:4]) + " |")
    cor = "*The travelling \"Cor Vulor\" was unmasked as the impostor Darinox on 2026-10-29; the real Cor is missing.*"
    party = "| Character | Level | Race | Class |\n|---|---|---|---|\n" + "\n".join(rows).replace("~~Cor Vulor~~", "Cor Vulor *(see note)*") + "\n\n" + cor + "\n\n"
    for title, body in sections(roster):
        if title.lower().startswith(("other characters", "changes from", "as stated in play")):
            party += f"## {title.replace('(see those `sessions/` files)', '').replace(' (full detail with timestamps: `sessions/2026-11-12.md` > Character notes)', '')}\n{body}\n"
    out.append({"type": "page", "id": "party", "channel": "kb", "md": party})

    # ---- world pages and the sketch map
    for name in WORLD:
        t = read(f"world/{name}.md")
        t = re.sub(r"^# .*\n", "", t)
        t = re.sub(r"^Citations as in.*$|^Citations: .*$", "", t, flags=re.M)
        t = re.sub(r"`(npcs|factions)\.md`", lambda m: "the " + {"npcs": "NPCs", "factions": "Factions"}[m.group(1)] + " tab", t).replace("`sessions/`", "the Sessions tab").replace("are in `onenote/`", "are on the Sessions tab")
        out.append({"type": "page", "id": name, "channel": "kb", "md": t})
    svg = re.sub(r"<!--.*?-->\s*", "", read("world/map.svg"), flags=re.S).strip()   # original drawing, inlined so it follows the theme
    out.append({"type": "page", "id": "map", "channel": "kb", "html": svg})

    # ---- sessions, split by channel
    for f in sorted((kb / "sessions").glob("20*.md")):
        t = f.read_text(encoding="utf-8")
        d, rich = f.stem, "## Summary" in t
        parts, ch, summary = {}, "recording" if rich else "onenote", None
        for title, body in sections(re.sub(r"^# .*\n", "", t)):
            if not title:                                    # file head: the one-line summary of a notes-only session
                m = re.search(r"\*\*Summary:\*\*\s*(.+)", body)
                if m and not rich: summary = ("onenote", m.group(1))
                continue
            if NOTES.match(title):                           # the heading itself is replaced by the channel's label
                ch = "onenote"
                if body.strip(): parts.setdefault(ch, []).append(body)
                continue
            if CHAT.match(title): ch = "chat"
            elif RECAP.match(title): ch = "recording"
            if ch == "recording" and title.lower() == "summary":
                summary = ("recording", body.strip()); continue
            parts.setdefault(ch, []).append(f"## {title}\n{body}")
        for i, (c, chunks) in enumerate(parts.items()):
            rec = {"type": "session", "id": d, "channel": c, "md": "\n".join(chunks), "order": i}
            if summary and summary[0] == c: rec["summary"] = summary[1]
            out.append(rec)
        if summary and summary[0] not in parts:              # a summary with no body (e.g. "no notes")
            out.append({"type": "session", "id": d, "channel": summary[0], "md": "", "summary": summary[1]})
    return out
