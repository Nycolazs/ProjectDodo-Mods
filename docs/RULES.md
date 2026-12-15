# The store's rules

[Português (Brasil)](RULES.pt-BR.md)

The short version: **share your own work, never the game's files.**

## What's allowed

| Kind | What it is | Where the files go |
| --- | --- | --- |
| `nookkit` | [NookKit JSON patches](NOOKKIT.md): text files that change the game's data in memory | `NookKit/Message/`, `NookKit/Bcsv/`, `NookKit/Pack/` (`.json`) |
| `luau` | Luau scripts (Project Dodo 0.13.0 or newer, game 3.0.3) | `scripts/`, with `scripts/main.luau` (the script that starts) and any other `.luau` files. Nothing else: put NookKit patches in a separate `nookkit` mod |
| `config` | Settings and other text files | `config/` (`.ini`, `.toml`, `.yaml`, `.json`, `.cfg`, `.txt`, `.md`) |
| `link` | A mod hosted somewhere else (for example a RomFS mod on GameBanana) | nothing but `mod.json`, a thumbnail and notes |

Every mod may also have, at the top of its folder: `thumbnail.png` or `thumbnail.jpg`, and notes such as `README.md`,
`LICENSE.txt` or `CHANGELOG.md`.

Limits: 1 MB a file, 4 MB a mod, 200 files, file and folder names made of letters, digits, `.`, `-` and `_`.
Thumbnails: PNG or JPG, 16 to 1024 pixels a side, 1 MB at most. (PNG thumbnails also show in the launcher; JPG ones
show on the web page only.)

## What isn't, and why

- **Game files, in any form**: anything taken from the game's RomFS or ExeFS, edited or not (`.sarc`, `.zs`,
  `.bfres`, `.bntx`, `.bcsv`, `.byml`, `.msbt`, `.pack`, textures, models, sounds, music…), the game's executables
  (`.nso`), dumps (`.nsp`, `.xci`, `.nca`) and keys (`.keys`, `.tik`). These belong to the game's publisher.
  Hosting them would break the law and could get this whole repository taken down by a DMCA notice, with every
  other author's mods. Project Dodo itself ships no game files for the same reason.
- **Whole game files turned into JSON.** A NookKit patch should hold your changes: a `Bcsv` patch only the rows you
  change, a `Pack` patch only the small parameter files you edit. Don't paste a complete game file as JSON.
- **Programs and scripts** other than Luau: `.exe`, `.dll`, `.so`, `.sh`, `.bat`, `.ps1`, `.py`, `.js`, `.lua`…
  Nobody can check that a program is safe, so the store takes none.
- **Archives** (`.zip`, `.7z`, `.rar`…): upload the files themselves, so the check can read them.
- **Someone else's work** without their permission, or under a licence that doesn't allow sharing it.
- **Harmful content**: malware, anything illegal, hateful or sexual content, personal data, and mods that harm
  people's saves on purpose.
- **Pictures ripped from the game's files** as thumbnails. Your own art or a screenshot you took is fine.

The pull request check refuses game files by their extension and by their first bytes (a game file renamed to `.json`
is still caught), refuses anything that isn't UTF-8 text, and checks every NookKit patch. A mod that passes is
published by itself; mods with scripts and `link` mods are looked at by a maintainer first. A RomFS mod can still be in the store as a **`link` mod**: its card shows a button
to the author's page. The store doesn't check those files; players download them from the author.

## Licences

Each mod names its licence in `mod.json` (`license`), with an [SPDX id](https://spdx.org/licenses/):

- `CC-BY-4.0`: others may share and change it if they credit you (a good default).
- `CC-BY-NC-4.0`: the same, but not for money.
- `CC0-1.0`: no conditions at all.
- `MIT`: common for code and scripts.
- `All-Rights-Reserved`: others may download and use it, nothing more. (Only for `link` mods, or if you are sure.)

**By sending a mod (a pull request or the submission form), you confirm that:**

1. you made it, or you have the right to share it under the licence you name;
2. it contains no game files and nothing that someone else owns without their permission;
3. you allow the store to host and redistribute its files unchanged (in its folder, as a zip on GitHub Releases, and
   in the launcher), and to show its name, description, thumbnail and statistics;
4. you can remove it from the store at any time (copies people already downloaded stay with them);
5. the maintainers may refuse or remove any mod.

The store's own tools and documentation are under the MIT licence ([LICENSE](../LICENSE)).
