"""Source adapters. Each module here has

    load(kb: pathlib.Path, opts: dict) -> list[dict]

returning records (no rendering, no privacy work: build_data.py does both for every record):

    {"type": "session", "id": "2026-11-19", "channel": "recording", "md": "...", "summary": "...", "order": 0}
    {"type": "page",    "id": "npcs",       "channel": "dm",        "md": "...", "title": "...", "order": 0}
    {"type": "meta",    "id": "asof",       "value": "Thu 2026-11-19"}

- type/id: what the record adds to. Several records (from any adapters) may target the same session or page;
  they become that entry's parts, ordered by channel (tools/sources.json) and then by "order".
- channel: an id from tools/sources.json. A record on a private channel is dropped before output.
- md: markdown in the notes' own dialect (citations like [TX 2026-11-19 01:02:03], [ON 2025-10-16]).
  "html" may be given instead for trusted markup (the sketch map); it is still checked for blocked words.
- summary (sessions only): a one-paragraph summary; the first channel that has one supplies the session's.
- title (optional): a heading shown above this part.
"""
