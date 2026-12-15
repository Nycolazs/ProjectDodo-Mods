# Moderation and takedowns

[Português (Brasil)](MODERATION.pt-BR.md)

## Before a mod is published

Every mod goes through **the automatic check** on its pull request ([the rules](RULES.md)) before anyone can
download it: file types, sizes, text only, no game files, NookKit patches that read, the author and the version.

- A mod that passes and only adds or updates its own folder is **merged by itself** and published within minutes.
- **A maintainer** reads the rest before it goes in ([the maintainers' checklist](MAINTAINERS.md)): mods with Luau
  scripts, `link` mods, mods being removed, and anything outside a mod's folder. They merge it, ask for changes, or
  close it with the reason.

That's why reports matter: a mod that breaks the rules is taken down as soon as a maintainer sees the report.

## Reporting a mod

If a mod is broken, harmful, contains game files, or isn't the uploader's work, open an issue with the
[**Report a mod** form](https://github.com/Nycolazs/ProjectDodo-Mods/issues/new?template=report-mod.yml). For
something you'd rather not say in public, write to the maintainers on the
[Project Dodo Discord](https://discord.gg/VJW9Dtdu7a).

## Copyright and takedown requests (DMCA)

If you own the rights to something in this store and want it removed:

- Open a **Report a mod** issue ("It isn't the uploader's work"), naming the mod and what is yours. The maintainers
  remove a mod that is reported in good faith while they look into it, usually within a few days.
- You can also send a notice to GitHub through its [DMCA process](https://docs.github.com/en/site-policy/content-removal-policies/dmca-takedown-policy):
  GitHub then acts on the repository directly.

A mod's author who thinks it was removed by mistake can answer in the report issue (or send GitHub a counter notice).

## What the maintainers do to remove a mod

1. Open a pull request deleting `mods/<id>/`. Once merged, the publish workflow closes the mod's page (its issue) and
   the hourly index drops it from the store (at most an hour).
2. Delete its releases and their tags (`<id>-v*`) on the Releases page, so the files can't be downloaded any more.
3. If needed, add the id to `blocked_ids` in `store.json` so it can't come back under the same id, and lock the
   issue.
4. For game files or someone else's work: also consider asking GitHub Support to purge the files from the
   repository's history (pull request refs keep them otherwise).

Players who installed the mod keep their copy; the launcher shows it as an installed mod that is no longer in the
store.

## Repeated breaking of the rules

Someone who uploads game files, malware or others' work on purpose is blocked from the repository (organisation or
user setting **Moderation → Blocked users**).
