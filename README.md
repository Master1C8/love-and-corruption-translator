# Love and Corruption Translator

Desktop launcher for real-time translation of **Love and Corruption v0.4.15**, a browser game by [Airell](https://airell.itch.io/love-and-corruption).

## Play

1. Install Google Chrome or Microsoft Edge. Extract the matching translator ZIP and open **Love and Corruption Translator**.
2. The first launch downloads the 588 MB v0.4.15 Public ZIP from the same Google Drive file linked on [Airell's itch.io page](https://airell.itch.io/love-and-corruption). The launcher checks the ZIP's SHA-256 before installing it locally. Leave about 1.3 GB of free disk space during setup. If the automatic download is unavailable, the setup dialog can open the official itch.io page. Use **Choose file** to select the Public ZIP or its extracted `LoveAndCorruption.html`. Subsequent launches reuse the installed game.
3. The panel downloads the selected language's VN Revival glossary and starts real-time translation as scenes appear. It uses a supported non-English browser language on first launch, with English as the fallback. Change the target in the English-language panel. If the glossary is unavailable, use **Retry failed** after the connection is restored.

Windows uses an x64 launcher and Python runtime. Windows on Arm requires x64 emulation. The macOS app bundles separate Apple Silicon and Intel Python runtimes and is ad hoc signed. The Windows executable is unsigned.

The translator opens the game in a separate browser profile and dismisses standalone blank Chrome windows in that profile. To carry existing saves across, export a save from the game in your usual browser, then import it in the translator's game window. Existing launcher profiles keep using their saved game path when it still works. To choose a download manually, pass `--game` and the path to the ZIP or its extracted HTML file. Closing the game ends the local helper.

Dialogue cards grow with their text, including right-to-left dialogue. Long scenes and battle introductions scroll above the shortcut grid. Long shortcut labels wrap, and the grid scrolls when it reaches its height limit.

The launcher embeds a four-glyph font for the navigation arrows. To regenerate it, run `python3 scripts/build-navigation-font.py` with FontTools 4.58.5 installed.

The game's main menu, its tabs, and dialogs opened from it stay in English for every translation language.

Open **Text size** in the translator panel to adjust the interface and story text from 50% to 130% for the selected translation language. Each translation starts at 85% for game controls and 100% for story text. The launcher saves separate sizes for each language and applies changes immediately. The original English uses the game's own sizes.

## Build and verification

On macOS with Python 3.9+ and MinGW-w64, run `python3 scripts/build.py` from a clean checkout of the source pushed to `origin/main`. The two ZIPs are written to `dist/` with a release provenance manifest. The build checks the pinned [Python runtime](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) archives against `scripts/runtime-lock.json`. The launcher ships the application icon and downloads the game at first launch. The build needs no translation credentials.

The application icon uses the game's `assets/favicon.png` from v0.4.15 Public. The source PNG has SHA-256 `fdb4547536b64b9982fb7aaa61c12aeaaeec7c1e91588847dae565d166f0ab1f`. The launcher artwork fits that image on a transparent 1024 × 1024 canvas and preserves its proportions.

```sh
node --test src/games/love-and-corruption/tests/adapter.test.js
python3 scripts/build.py --bundle-only
python3 -m unittest discover -s tests -v
```

The automated browser test uses a synthetic page, an isolated Chrome profile, a stubbed glossary response, and a stubbed provider. It checks that translation waits for the glossary and uses the approved terms in the game window. The launcher checks Airell's itch.io ZIP against SHA-256 `9d72dd794fb1b4bbb406aa2aaedee0ef035b137fcc7b7cff79fceb90a8352bed`.

The shared translator panel, translation runtime, settings, cache, provider registry, and credential helper come from [CoC2 Translator](https://github.com/Master1C8/coc2-translation-mod/tree/3180aa24838b3d25c8cbe93ddc9c7b67430b9b98) under its license. This launcher starts an HTML game in a dedicated Chromium window and applies site glossary terms with either Google Translate or an OpenAI-compatible provider. Browser attachment and the helper are restricted to loopback. Provider keys use macOS Keychain or Windows Credential Manager.

The standalone HTML in the official ZIP identifies Twine/SugarCube 2.33.1 and has SHA-256 `e69c26fc3123b660397e06bd1b047d688ab1cc664e1be89372d6a03a83cdde14`. The launcher verifies the game's Twine identity before attaching the translator.
