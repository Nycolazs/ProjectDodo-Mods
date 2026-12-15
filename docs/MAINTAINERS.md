# The maintainers' checklist

[Português (Brasil)](MAINTAINERS.pt-BR.md)

Maintainers are the people with write access, listed in `store.json` (`maintainers`). They may update any mod and
submit mods for others.

## What is merged by itself

When **Mod check** passes on a pull request that changes only one mod's folder (`mods/<id>/`), has no Luau script
and isn't a `link` mod, the **Auto-merge** workflow approves it, squash-merges it (pinned to the commit that was
checked) and starts Publish.
You only review the pull requests labelled **`needs-review`**: script mods, `link` mods, mods being removed, and
anything outside one mod's folder. Add the **`hold`** label to keep a pull request from being merged while you look
into it (after removing it, merge by hand or wait for the next push). Store files (`.github/`, `tools/`, `schema/`,
`store.json`, `site/`) still need their Code Owner.
If something that shouldn't be in the store got in, follow [the moderation steps](MODERATION.md).

## Reviewing a mod's pull request

- [ ] **Mod check** is green, and **it ran from main's rules**: the pull request changes only `mods/<id>/`. A pull
      request from someone else that touches `.github/`, `tools/`, `schema/`, `store.json` or `site/` is never
      merged as a mod: the check runs the workflow file from the pull request itself, so such a pull request could
      fake its own result. (Code owners are required for those paths.)
- [ ] The files are what `kind` says, and they are the author's work. Open them: NookKit patches hold names and new
      values, not whole game files pasted as JSON. A `Pack` patch is a whole BYML file: it should be a small
      parameter file, not a big chunk of the game.
- [ ] Nothing harmful, offensive or illegal in the name, description, files or thumbnail. The thumbnail isn't art
      ripped from the game.
- [ ] A `link` mod points to the author's own page (https), and its description says what it is.
- [ ] `author.github` is the person who opened the pull request (the check enforces it, except for maintainers).
      For a mod submitted through the **Submit a mod** form: the issue's author is in `author.github`, and the pull
      request links the issue.
- [ ] The licence allows the store to share it.
- [ ] For an update: the version was raised and the `changelog` says what changed.
- [ ] Merge with **Squash and merge**. The publish workflow then makes the release and the mod's issue; check its
      summary in the Actions tab.

## Turning a "Submit a mod" issue into a pull request

1. Download the attached files and check them as above.
2. Make `mods/<id>/` with a `mod.json` whose `author.github` is the issue's author; run
   `python3 tools/store.py check mods/<id>` and paste the `files` list it prints.
3. Open the pull request with "Closes #<issue>" and merge it after the check passes.

## Changes to the store itself

- Run the tests: `python3 -m unittest discover -s tests` and, if you have it, `actionlint`.
- Keep the workflows' permissions minimal and keep the actions pinned to a commit (Dependabot proposes updates).
- Never use `pull_request_target` or `workflow_run` with the pull request's files: they would run with write access.
- Renaming the store: `python3 tools/store.py set-repo OWNER/NAME`, then change Project Dodo's `store.index_url`
  default (launcher) to the new Pages address.

## When something goes wrong

- **Publish failed half-way:** run it again (Actions → Publish → Run workflow). It is idempotent: what exists is
  kept, what is missing is made.
- **A version was changed without raising it:** the publish summary says "already published with other files". Ask
  for a version bump; the old zip stays as it was.
- **The index is stale:** Actions → Index → Run workflow. GitHub turns scheduled workflows off after 60 days without
  activity in the repository: turn it on again there.
- **A takedown:** [Moderation](MODERATION.md).
