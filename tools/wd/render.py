"""Shared text pipeline for every Winterdeep source: privacy scrub, section filtering and markdown -> HTML.

Every adapter's text goes through here (build_data.py does it, adapters never render), so a new source gets
the same privacy rules as the old ones. Call configure() once before rendering.
"""
import html, json, pathlib, re

PEOPLE, BLOCK, SESSION_DATES = [], None, set()
DROP_SECTIONS = re.compile(r"^(quotes|uncertain|conflicts|group chat|recordings that are|sources|.*possibly misheard)", re.I)
DROP_LINES = re.compile(r"^\s*[-*]?\s*\**(sources?|length|timestamps|who seems present|source|correction|name note)\b|^>\s*\*\*(correction|name note|date uncertain)", re.I)


def configure(kb, session_dates):
    """Load the private name list from the notes (never from this public repo) and the known session dates."""
    global PEOPLE, BLOCK, SESSION_DATES
    priv = json.loads((pathlib.Path(kb) / ".claude" / "publish_scrub.json").read_text(encoding="utf-8"))
    PEOPLE = [tuple(p) for p in priv["people"]]
    BLOCK = re.compile(priv["block"] + r"|transcript|Whisper", re.I)
    SESSION_DATES = set(session_dates)


def blocked(js):
    """Words that must never be published, found in the built output (tags ignored)."""
    return sorted(set(m.group(0) for m in BLOCK.finditer(re.sub(r"<[^>]+>", " ", js))))


FIXUPS = [
    (r"Family name per \w+ \(2026-11-13, \"I think\"\); the notes write \"Neverwinter\", and in play it's heard as \"Neverember\"\.",
     "Family name as the players recall it; the notes also write \"Neverwinter\"."),
    (r"\s*\[(?:heard|Heard)\b[^\]]*\]", ""), (r"\s*\((?:heard|Heard|also heard)\b[^)]*\)", ""),
    (r"\s*\[\"[^\]]*\"(?:, \d{2}:\d{2}:\d{2})?\]", ""),            # ["player's take"]
    (r"\s*\((?:see|See) Uncertain\)", ""),
    (r";?\s*see `[^`]+`", ""), (r" \(including the Christmas/Santa one-shot, out of scope\)", " (including a Christmas one-shot)"), (r"\s*\*\(uncertain\)\*", " (uncertain)"),
    (r"\s*\((?:\d{2}:\d{2}:\d{2})[^)]*\)", ""),                      # (00:13:29–00:13:32)
    (r"\b\d{2}:\d{2}:\d{2}(?:\s*[–-]\s*\d{2}:\d{2}:\d{2})?", ""),     # stray timestamps
    (r"\s*\([\s,;]*\)", ""), (r"\s*\[[\s,;]*\]", ""), (r"(?:,\s*){2,}", ", "), (r"\s+([,.;])", r"\1"), (r"(?<=\S)[ \t]+\)", ")"),   # [, ] left by removed timestamps (24 on 2026-12-04)
    (r"\|\s*,\s*", "| "),
]


def scrub(t):
    for a, b in FIXUPS[:1] + PEOPLE + FIXUPS[1:]:
        t = re.sub(a, b, t)
    return t


# ---- tiny markdown -> html ----------------------------------------------
def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<i>\1</i>", s)
    s = re.sub(r"~~(.+?)~~", r"<s>\1</s>", s)
    s = re.sub(r"\[([^\]]+)\]\((?:\.\./)?sessions/(\d{4}-\d{2}-\d{2})\.md\)", r'<a href="#s-\2">\1</a>', s)
    # allowlisted targets stay links: the D&D Toolbox sites and this site's own public data files
    s = re.sub(r"\[([^\]]+)\]\((https://wernercd\.github\.io/[\w./#?=%&;-]*|[\w-]+\.json)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\[([^\]]+)\]\((?!https://wernercd\.github\.io/)[^)]*\)", r"\1", s)  # other relative links -> text
    # citations -> session links:  [ON 2025-06-12], [TX 2026-10-29 01:36:19], [ON 2025-10-16; 2026-01-02]
    def cite(m):
        body = m.group(1)
        body = re.sub(r"(\d{4}-\d{2}-\d{2})", r'<a href="#s-\1">\1</a>', body)
        body = re.sub(r"\b(\d{2}:\d{2}:\d{2})\b", "", body)
        body = re.sub(r"\bTX\b", "session", body).replace("ON ", "notes ").replace("AQ", "quest list").replace("PH ", "table photo ")
        return f'<span class="cite">[{re.sub(r"\s+", " ", body).strip(" ,;")}]</span>'
    s = re.sub(r"\[((?:ON|TX|AQ|PH|chat)\b[^\]]*)\]", cite, s)
    s = re.sub(r"\b(?:ON|TX) (\d{4}-\d{2}-\d{2})", r'<a href="#s-\1">\1</a>', s)  # bare refs in table cells
    # any other bare date that is a known session -> link (skip ones already inside a link)
    s = re.sub(r'(<a [^>]*>.*?</a>)|\b(\d{4}-\d{2}-\d{2})\b',
               lambda m: m.group(1) or (f'<a href="#s-{m.group(2)}">{m.group(2)}</a>' if m.group(2) in SESSION_DATES else m.group(2)), s)
    s = re.sub(r"\[(\d{2}:\d{2}:\d{2}(?:[–-]\d{2}:\d{2}:\d{2})?(?:, \d{2}:\d{2}:\d{2})*)\]", "", s)  # bare timestamps
    return s


def md(text):
    out, lines, i = [], text.splitlines(), 0
    def para(buf):
        if buf: out.append("<p>" + inline(" ".join(buf)) + "</p>")
    buf = []
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            para(buf); buf = []; i += 1; continue
        m = re.match(r"^(#{1,5})\s+(.*)", ln)
        if m:
            para(buf); buf = []
            lvl = min(len(m.group(1)) + 1, 5)
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>"); i += 1; continue
        if ln.startswith("|"):
            para(buf); buf = []
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            head, body = rows[0], [r for r in rows[1:] if not re.match(r"^:?-{2,}", r[0] or "--")]
            head, body = [inline(c) for c in head], [[inline(c) for c in r] for r in body]
            # a column the scrub left empty (e.g. "Timestamp" once the times are removed) is dropped
            keep = [j for j in range(len(head)) if not body or any(j < len(r) and re.sub(r"<[^>]+>|\s", "", r[j]) for r in body)]
            out.append('<div class="tbl"><table><thead><tr>' + "".join(f"<th>{head[j]}</th>" for j in keep) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{r[j] if j < len(r) else ''}</td>" for j in keep) + "</tr>" for r in body) + "</tbody></table></div>")
            continue
        if ln.startswith(">"):
            para(buf); buf = []
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i].lstrip("> ").rstrip()); i += 1
            out.append("<blockquote>" + inline(" ".join(q)) + "</blockquote>"); continue
        if re.match(r"^\s*([-*]|\d+[.)]|[a-z][.)]|[ivx]+[.)])\s+", ln):
            para(buf); buf = []
            stack = []  # (indent, tag)
            while i < len(lines) and (re.match(r"^\s*([-*]|\d+[.)]|[a-z][.)]|[ivx]+[.)])\s+", lines[i]) or (lines[i].startswith("  ") and lines[i].strip() and stack)):
                l = lines[i]
                m2 = re.match(r"^(\s*)([-*]|\d+[.)]|[a-z][.)]|[ivx]+[.)])\s+(.*)", l)
                if not m2:  # continuation line
                    out[-1] = out[-1][:-5] + " " + inline(l.strip()) + "</li>"; i += 1; continue
                ind, mark, txt = len(m2.group(1)), m2.group(2), m2.group(3)
                tag = "ol" if re.match(r"\d", mark) else "ul"
                while stack and stack[-1][0] > ind:
                    out.append(f"</{stack.pop()[1]}>")
                if not stack or stack[-1][0] < ind:
                    if stack and out[-1].endswith("</li>"):
                        out[-1] = out[-1][:-5]
                        stack.append((ind, tag + "|li"))
                    else:
                        stack.append((ind, tag))
                    out.append(f"<{tag}>")
                out.append("<li>" + inline(txt) + "</li>"); i += 1
            while stack:
                ind, tag = stack.pop()
                if tag.endswith("|li"):
                    out.append(f"</{tag[:2]}></li>")
                else:
                    out.append(f"</{tag}>")
            continue
        buf.append(ln.strip()); i += 1
    para(buf)
    return "\n".join(out)


def sections(text):
    """Split on '## ' headings -> list of (title, body)."""
    parts = re.split(r"^## +(.*)$", text, flags=re.M)
    res = [("", parts[0])]
    for k in range(1, len(parts), 2):
        res.append((parts[k].strip(), parts[k + 1]))
    return res


def clean(text, keep_head=False):
    keep = []
    for title, body in sections(text):
        if not title:
            if keep_head: keep.append(body)
            continue
        if DROP_SECTIONS.match(title):
            continue
        keep.append(f"## {title}\n{body}")
    t = "\n".join(keep)
    t = "\n".join(l for l in t.splitlines() if not DROP_LINES.match(l))
    return scrub(t)
