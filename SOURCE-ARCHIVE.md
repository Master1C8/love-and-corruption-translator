# Source-only recovery for 0.1.20

The canonical editable checkout is `main` in `Master1C8/love-and-corruption-translator`.
The archival build used `5423dbdf16e3738ff0e0274ebade5edbfb7af7a5`. GitHub independently restored all 34 paths at this revision, including file modes and Git blob hashes.

## Restore the delivered packages

The [maintainer-only recovery draft](https://github.com/Master1C8/love-and-corruption-translator/releases/tag/untagged-37e740aaa9d64d16243f) contains the exact delivered bytes.
Authenticate to GitHub as a maintainer, then download the required assets into a scratch directory.

```sh
gh release download source-recovery-0.1.20-5423dbd --repo Master1C8/love-and-corruption-translator --dir restored-release
shasum -a 256 restored-release/*
```

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `Love-and-Corruption-Translator-macOS-0.1.20.zip` | 52632196 | `dd468483905cce992ea6454ddf0b9a923cd100dabeee359e82d210e6d4f06b6f` |
| `Love-and-Corruption-Translator-Windows-0.1.20.zip` | 11500010 | `df820f1a0d7ee007f410c688cf940269295700f07f340ae8fe413f885af952ad` |

All listed assets were downloaded from the draft and independently verified by size, SHA-256, and archive integrity.

## Rebuild

Use the [documented build steps](ARCHIVE.md) with the current editable checkout.
The normal CPython 3.12.15 build downloaded and checked all three pinned runtime archives and produced Windows and macOS ZIPs. The staged launcher suite and Node adapter tests passed.
Existing runtime and visual acceptance remains tied to the delivered artifacts and their recorded environments.

The earlier gallery review remains on hold. Its pending review inputs and locally retained evidence are outside the installer recovery record.
