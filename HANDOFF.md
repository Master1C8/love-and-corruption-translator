## Offline panel regressions, 2026-12-19

Local source after Love and Corruption 0.1.18 (c15c7b6), targeting Windows and macOS. The shared panel follows CoC2 at 7795dff. The existing locale catalog and game adapter are unchanged. Diagnostic JS bundle SHA-256 `8aef4b4f9125a53b0ef70b7e009062f6337760fcf3851f8d1a91e1667c592345`.

The CoC2 repository's `tests/panel-interactions.cjs` accepts this game's generated JS bundle as an argument. Run it with Node, Playwright and an isolated Chromium executable in `VNREVIVAL_CHROME`. A fresh page intercepts helper requests. No provider credentials or live responses are required.

- PASS — Hold model discovery, change selection and release the reply. The displayed, persisted and requested models agree. Other settings remain enabled. Changing endpoint or provider discards stale responses.
- PASS — Invalid custom addresses with credentials, query strings, fragments, remote HTTP and traversal leave the prior valid address in storage. The editor shortcut is ignored and the same shortcut outside it sends the selected model.
- PASS — In a second isolated run, switched through all presets, submitted a masked dummy key once, checked local storage, reopened saved Unicode prompt and glossary settings, and restored an out-of-bounds legacy position. A legacy address containing a query was cleared on reload.
- PASS — Help dispatch remains available during refresh. Dragging the expanded panel and resizing from 1280×720 to 680×460 and 640×480 keeps the panel reachable. Collapse and reopen work.
- PASS — Manual model entry uses an inline field. Enter or leaving the field saves the ID. Escape discards it. Choosing the empty option keeps the existing ID.
- PASS — Tested the local v0.4.15 SugarCube game in isolated Chromium with local resource interception and synthetic helper replies. Verified 31 languages, manual ID entry, guide dispatch, resize, collapse and provider change. The earlier JS-only position correction still left the panel at x=950. CSS viewport bounds brought the full 330×432 panel inside 680×460 at x=350.

All ten launcher tests passed after restoring panelLocale and rerunning the staged bundle. The guide dispatch targets /ru/games/love-and-corruption#translation-how-title. The separate game download action still targets itch.io.

No public archive was created or replaced. Full native launcher and gameplay verification on each target, live providers, real vaults, visual inspection and final external navigation remain open.
