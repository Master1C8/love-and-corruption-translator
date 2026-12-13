# Source recovery

The Windows and macOS packages below contain launcher 0.1.17. VN Revival
distributed these exact bytes under site release 0.1.6 on December 13, 2026.
Both packages record source commit `89365ec21fb252d7dd1a3649363b98a1f6efb645`
in `vnrevival-release.json`.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| `Love-and-Corruption-Translator-Windows-0.1.17.zip` | 11,498,788 | `70e14c11adb4d5d62b9187ac3ffb4eaa5ab5c1a26373858ef3c15f72f3ba96ff` |
| `Love-and-Corruption-Translator-macOS-0.1.17.zip` | 52,630,975 | `f0aaf83c51f843c70367294b58ca55f312b1864266d691246fbd47a23925b787` |

## Restore the distributed packages

Authenticate GitHub CLI as `Master1C8` to download from the recovery draft.
Use a new destination and compare the printed hashes to the manifest above.

```sh
mkdir -p .build/recovered
gh release download archive-v0.1.17 \
  --repo Master1C8/love-and-corruption-translator \
  --pattern 'Love-and-Corruption-Translator-*-0.1.17.zip' \
  --dir .build/recovered
shasum -a 256 .build/recovered/*.zip
```

## Rebuild from source

Check out `main` from `https://github.com/Master1C8/love-and-corruption-translator.git`
on macOS. With Python 3.9+ and x86_64 MinGW-w64 installed, fetch `origin/main`,
confirm the working tree is clean and HEAD matches `origin/main`, then run
`python3 scripts/build.py`. It retrieves and verifies the three pinned runtime
archives in `scripts/runtime-lock.json` and writes the platform packages to
`dist/`. The launcher assets and vendored translator code are tracked in Git.
The launcher accesses the game and any configured provider credentials at
runtime.

On December 13, 2026, the normal build ran against the pinned release commit
with an empty runtime cache and output directory. Both restored draft ZIPs
passed their archive integrity checks and matched the VN Revival downloads.
Every rebuilt macOS package file matched the distributed payload. Every
rebuilt Windows package file matched except for the executable timestamp and
checksum fields. Use the retained ZIPs for byte-exact recovery.

The Node adapter tests passed. The synthetic browser test passed in isolation
and timed out at different assertions in two full-suite runs.

## Glossary and gallery evidence

The final English source, translated glossary layers, source notes, and
editorial record are tracked together. The launcher retrieves the glossary
from VN Revival at runtime. [SiteForMods glossary
directory](https://github.com/Master1C8/SiteForMods/tree/f23a2758c84e84252c6c53795428fb8babc3a706/data/games/love-and-corruption)

The earlier screenshot gallery review remains on hold. Its review packets and
source images are retained locally. The package recovery and rebuild checks
exercise the launcher packaging and leave the gallery acceptance status open.
