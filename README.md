# Love and Corruption Translator

Desktop launcher for real-time translation of **Love and Corruption v0.4.15**, a browser game by [Airell](https://airell.itch.io/love-and-corruption).

## Play

1. Install Google Chrome or Microsoft Edge. Extract the matching translator ZIP and open **Love and Corruption Translator**.
2. The first launch downloads the 588 MB v0.4.15 Public ZIP from VN Revival, checks its SHA-256, and installs it in the launcher's application data directory. Leave about 1.3 GB of free disk space during setup. Subsequent launches reuse the installed game.
3. The panel downloads the selected language's VN Revival glossary and starts real-time translation as scenes appear. It uses a supported non-English browser language on first launch and falls back to Russian. Change the target in the panel. English restores the source text. If the glossary is unavailable, use **Retry failed** after the connection is restored.

Windows uses an x64 launcher and Python runtime. Windows on Arm requires x64 emulation. The macOS app bundles separate Apple Silicon and Intel Python runtimes and is ad hoc signed. The Windows executable is unsigned.

The translator opens the game in a separate browser profile and dismisses standalone blank Chrome windows in that profile. To carry existing saves across, export a save from the game in your usual browser, then import it in the translator's game window. Existing launcher profiles keep using their saved game path when it still works. To launch an extracted copy manually, pass `--game` and the path to its HTML file. Closing the game ends the local helper.

## Build and verification

On macOS with Python 3.9+ and MinGW-w64, run `python3 scripts/build.py`. The two ZIPs are written to `dist/`. The build checks the pinned [Python runtime](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) archives against `scripts/runtime-lock.json`. The launcher ships the application icon and downloads the game at first launch. The build needs no translation credentials.

The application icon uses the game's `assets/favicon.png` from v0.4.15 Public. The source PNG has SHA-256 `fdb4547536b64b9982fb7aaa61c12aeaaeec7c1e91588847dae565d166f0ab1f`. The launcher artwork fits that image on a transparent 1024 × 1024 canvas and preserves its proportions.

```sh
node --test src/games/love-and-corruption/tests/adapter.test.js
python3 scripts/build.py --bundle-only
python3 -m unittest discover -s tests -v
```

The automated browser test uses a synthetic page, an isolated Chrome profile, a stubbed glossary response, and a stubbed provider. It checks that translation waits for the glossary and uses the approved terms in the game window. The launcher checks the downloaded original archive against SHA-256 `19e8b03e3f7fd07c64e93676129319e7d3b82b8c3f55be7cfd74e5c97ee2b823`.

The shared translator panel, translation runtime, settings, cache, provider registry, and credential helper come from [CoC2 Translator](https://github.com/Master1C8/coc2-translation-mod/tree/3180aa24838b3d25c8cbe93ddc9c7b67430b9b98) under its license. This launcher starts an HTML game in a dedicated Chromium window and applies site glossary terms with either Google Translate or an OpenAI-compatible provider. Browser attachment and the helper are restricted to loopback. Provider keys use macOS Keychain or Windows Credential Manager.

The inspected public itch.io entry point identified Twine/SugarCube 2.33.1 and had SHA-256 `b6c3e275f860af3c14a5eb026a7cd8e82318807ef11f4d42da9e042035329985`. Its raw bytes are not bundled. The launcher matches the game's Twine identity so the downloaded and hosted HTML can differ in wrapper markup.
