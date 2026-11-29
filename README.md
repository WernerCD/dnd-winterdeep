# Winterdeep Campaign

A players' journal for our Thursday-night D&D 5e campaign, Winterdeep: where the party is, quests, sessions, NPCs, places, factions, items, lore and a timeline.

Live: https://wernercd.github.io/dnd-winterdeep/ (static site in `site/`, deployed by GitHub Pages on every push to `main`).

## Updating
`site/data.js` is generated from the private campaign notes kept outside this repo:

```
python tools/build_data.py --kb <path to the private notes>      # --check validates without writing
```

The build publishes campaign content only. It replaces players with their characters and leaves out session recordings, transcripts, quotes and chat. If any blocked word gets through, it stops with an error. Add a change-log entry in `site/changes.html` for each update.

Then run `python tools/check_site.py`. CI runs it before every deploy, because CI can't rebuild `data.js`: the notes never leave the PC. It checks the pages (index, changes, 404), and that `data.js` is the generated file, carries only public channels (never `chat`) and contains no local file paths or unrendered links to notes files.

## Sources and channels (data is separate from display)
- **Sources** are read by adapters in `tools/wd/adapters/` (listed in `tools/sources.json`):
  - `kb`: the notes themselves (state, roster, world pages, sketch map, session files). A session file is split by channel: the recording recap, the table notes and the group chat.
  - `feeds`: drop-in markdown files under `<notes>/feeds/`, each with a small `channel:` / `target:` header (see `tools/wd/adapters/feeds.py`). Use one to add a DM handout, a D&D Beyond export or a player's write-up to a session or page, or to start a session that has no other notes. No code needed.
  - A new kind of reader is a new module with `load(kb, opts) -> records` (contract in `tools/wd/adapters/__init__.py`) plus a line in `sources.json`.
- **Channels** (`sources.json`) label where each piece came from. `public: false` channels (group chat) never leave the build.
- **The build** (`tools/build_data.py`) merges records, so several channels can add to one session or page. Every record goes through the same privacy scrub and markdown renderer (`tools/wd/render.py`), and the result is checked for blocked words.
- **The display** (`site/app.js`) only decides how it looks. It reads `window.WD` (schema 2: `pages{tab: [part]}`, `sessions[{..., parts}]`, `part = {ch, title?, html}`). When a tab has more than one channel, each part shows its source and a "Show:" row lets readers hide sources (remembered in this browser).

Part of the D&D Toolbox and follows its shared conventions (`WernerCD/dnd`, `STYLE.md`).

Unofficial fan content, not affiliated with or endorsed by Wizards of the Coast.
