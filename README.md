# Love and Corruption Translator

Real-time translation adapter in development for the English public build of Love and Corruption v0.4.15. The game-specific adapter implements the DOM contract from [CoC2 Translator](https://github.com/Master1C8/coc2-translation-mod) at `3180aa24838b3d25c8cbe93ddc9c7b67430b9b98`.

The official [itch.io build](https://airell.itch.io/love-and-corruption) is a Twine game compiled with Tweego 2.1.1 and SugarCube 2.33.1. The inspected HTML entry point had SHA-256 `b6c3e275f860af3c14a5eb026a7cd8e82318807ef11f4d42da9e042035329985`. The adapter distinguishes passage prose from choices and keeps unrendered passages, save metadata, and editable fields out of translation.

Run the adapter checks with `node --test src/games/love-and-corruption/tests/adapter.test.js`. These test classification and exclusions in isolation. Launcher integration, runtime checks, and packaging are pending.
