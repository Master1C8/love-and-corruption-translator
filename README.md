# Love and Corruption Translator

Desktop launcher for real-time translation of the downloaded **Love and Corruption v0.4.15** browser game. The game is distributed separately by [Airell on itch.io](https://airell.itch.io/love-and-corruption).

## Play

1. Extract the game download. Keep its HTML entry point and assets together.
2. Install Google Chrome or Microsoft Edge. Extract the matching translator ZIP and open **Love and Corruption Translator**.
3. Choose `LoveAndCorruption.html` from the extracted v0.4.15 Public folder. In the game window, select a target language in the translator panel. English restores the source. The panel also has the original-text toggle, cache controls, and optional OpenAI-compatible provider settings.

Windows uses an x64 launcher and Python runtime. Windows on Arm requires x64 emulation. The macOS app bundles separate Apple Silicon and Intel Python runtimes and is ad hoc signed. The Windows executable is unsigned.

The translator opens a separate browser profile. To carry existing saves across, export a save from the game in your usual browser, then import it in the translator's game window. Keep the HTML at the same path to retain that file's browser storage. To select a different file, pass `--game` and its path to the launcher executable, or move the old game directory and select the new file when prompted. Closing the game ends the local helper.

## Build and verification

On macOS with Python 3.9+ and MinGW-w64, run `python3 scripts/build.py`. The two ZIPs are written to `dist/`. The build checks the pinned [Python runtime](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) archives against `scripts/runtime-lock.json`. The build contains no game assets and needs no translation credentials.

```sh
node --test src/games/love-and-corruption/tests/adapter.test.js
python3 scripts/build.py --bundle-only
python3 -m unittest discover -s tests -v
```

The automated browser test uses a synthetic page, an isolated Chrome profile, and a stubbed provider. A separate macOS attachment check used the supplied public v0.4.15 archive (SHA-256 `19e8b03e3f7fd07c64e93676129319e7d3b82b8c3f55be7cfd74e5c97ee2b823`). The panel attached to the main menu, translated a custom choice in the first intro passage with a stubbed provider, and the translated choice advanced to the next passage. The original-text toggle and authenticated local bridge also passed. Live provider calls, native Windows execution, and later game routes are unverified. There is no reviewed game glossary bundled with this build.

The shared translator panel, translation runtime, settings, cache, provider registry, and credential helper are reused verbatim from [CoC2 Translator](https://github.com/Master1C8/coc2-translation-mod/tree/3180aa24838b3d25c8cbe93ddc9c7b67430b9b98) under its license. The platform launchers swap CoC2's Steam/Electron entry point for a downloaded HTML file in a dedicated Chromium window. Browser attachment and the helper are restricted to loopback. Provider keys use macOS Keychain or Windows Credential Manager.

The inspected public itch.io entry point identified Twine/SugarCube 2.33.1 and had SHA-256 `b6c3e275f860af3c14a5eb026a7cd8e82318807ef11f4d42da9e042035329985`. Its raw bytes are not bundled. The launcher matches the game's Twine identity so the downloaded and hosted HTML can differ in wrapper markup.
