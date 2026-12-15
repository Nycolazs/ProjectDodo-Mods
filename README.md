# Project Dodo Mod Store

[Português (Brasil)](README.pt-BR.md)

Mods for [Project Dodo](https://github.com/Nycolazs/ProjectDodo), shared by the community. Anyone can publish a mod,
anyone can download one, and every mod shows how many people liked and downloaded it.

- **Browse:** in the Project Dodo launcher (**Mods → Mod Store**), or on the web at
  <https://nycolazs.github.io/ProjectDodo-Mods/>.
- **Publish your mod:** [step by step, right in your browser](CONTRIBUTING.md). No Git or programming needed.
- **Rules:** [what the store accepts, and why](docs/RULES.md).

The store has no server of its own: it is this GitHub repository. Mods are folders in [`mods/`](mods/), each version
is a zip on a [Release](https://github.com/Nycolazs/ProjectDodo-Mods/releases), each mod has an
[Issue](https://github.com/Nycolazs/ProjectDodo-Mods/issues?q=label%3Amod) as its page, and the list the launcher
reads (`index.json`) is on GitHub Pages.

## What the store accepts

**Only mods without game files.** That means:

- **NookKit JSON patches**: small text files that change the game's data (texts, table rows, parameters) in memory
  while you play. The game's files on your disk never change. [How to make one](docs/NOOKKIT.md).
- **Luau scripts** (Project Dodo 0.13.0 and newer runs them). A script mod is installed turned off, and the launcher
  asks before it is turned on.
- **Configuration and text files**, such as a settings preset.
- **A thumbnail** (PNG or JPG) for the store.

A mod made of **game files** (RomFS files: textures, models, `.sarc`, `.zs`, `.bfres`, `.bntx`, `.bcsv`, `.byml`…) is
never hosted here: those files belong to the game's publisher, and sharing them could take the whole store down
(DMCA). Such a mod can still be **listed** as a "link" mod: the store shows it, with a button to the page where its
author hosts it (for example GameBanana). Read more in [the rules](docs/RULES.md).

## How downloads and likes work

- **Downloads** are counted by GitHub: each time someone downloads a mod's zip (from the launcher or the web), GitHub
  adds one to that file's download count. A mod's downloads are the total for all its versions. The numbers are
  refreshed every hour.
- **Likes** are 👍 reactions on the mod's page (its Issue). To like a mod, open its page (the launcher's
  **Like / comment** button does that) and click 👍 on the first post. You need a free GitHub account; one account
  counts once. The page is also where you leave comments, questions and bug reports for the author.
- **Updated** is when its newest version was published.

## Installing a mod

In the Project Dodo launcher, open **Mods**, then **Mod Store**. Pick a mod and click **Install**: the launcher
downloads it, checks that it is exactly the file the store published (size and SHA-256), and adds it to your mods,
turned on. Updates show up there too.

Without the launcher: download the zip from the mod's Release and import it on the launcher's Mods page
(**Import zip**).

## For mod authors

- [How to publish your mod](CONTRIBUTING.md) (and how to update it)
- [How to make a NookKit mod](docs/NOOKKIT.md)
- [What's allowed and what isn't](docs/RULES.md)
- [Moderation and takedowns](docs/MODERATION.md)
- [The licence of what you submit](docs/RULES.md#licences)

For maintainers: [the maintainers' checklist](docs/MAINTAINERS.md).

## Licence

The store's tools, workflows and documentation are under the [MIT licence](LICENSE). Each mod has its own licence,
named in its `mod.json` (`license`); see [Licences](docs/RULES.md#licences). Project Dodo and this store are fan
projects, not affiliated with or endorsed by Nintendo. Animal Crossing is a trademark of Nintendo.
