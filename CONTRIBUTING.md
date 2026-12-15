# How to publish your mod

[Português (Brasil)](CONTRIBUTING.pt-BR.md)

You can do everything in your web browser, on github.com. You don't need Git, a terminal or any programming. It takes
about ten minutes the first time.

**Before you start**

- A free [GitHub account](https://github.com/signup).
- Your mod, **without game files** ([the rules](docs/RULES.md)). For a NookKit mod: your `.json` patches.
- Optional: a picture for the store, `thumbnail.png` (or `.jpg`), square, 256×256 pixels is a good size, at most
  1 MB. Use your own picture or a screenshot you took; not art taken out of the game's files.

## 1. Choose your mod's id

The id is your mod's short name in the store: lowercase letters, digits and dashes, 3 to 48 characters. For example
`cozy-greetings`. It can't change later, so pick one you like. It must not be taken yet: look in
[`mods/`](mods/).

## 2. Prepare the folder on your computer

Make a folder named after the id, and put your mod's files in it like this:

```text
cozy-greetings/
├── mod.json             ← the description of your mod (step 3)
├── thumbnail.png        ← optional
├── README.md            ← optional: notes for players
└── NookKit/
    ├── Message/         ← NookKit message patches (.json)
    ├── Bcsv/            ← NookKit table patches (.json)
    └── Pack/            ← NookKit pack patches (.json)
```

- **NookKit mods:** the patches go in `NookKit/Message/`, `NookKit/Bcsv/` or `NookKit/Pack/`. If your mod had them in
  `romfs/NookKit/...` or `atmosphere/contents/01006F8002326000/romfs/NookKit/...`, take the `NookKit` folder out and
  put it here. Skyline and NookKit's own runtime aren't needed: leave them out.
- **Config mods:** put the files in `config/`.
- **Luau mods:** put the scripts (`.luau`) in `scripts/`.
- **Link mods** (a mod made of game files, hosted elsewhere): only `mod.json`, a thumbnail and notes.

## 3. Write mod.json

Copy [`templates/nookkit-mod.json`](templates/nookkit-mod.json) (or [`templates/link-mod.json`](templates/link-mod.json)
for a link mod) into your folder as `mod.json`, open it with any text editor (Notepad works) and fill it in:

| Field | What to write |
| --- | --- |
| `id` | Your mod's id: exactly the folder's name. |
| `name` | The name players see. |
| `author.github` | **Your GitHub login** (the name in your GitHub address). Only this account can update the mod. |
| `author.name` | The name shown as the author. |
| `version` | `1.0.0` for the first version. |
| `description` | What your mod does, in one or two sentences. |
| `tags` | A few words to find it, lowercase: `["text", "villagers"]`. |
| `kind` | `nookkit`, `config`, `luau` or `link`. |
| `game_version` | `3.0.3` |
| `min_dodo_version` | The oldest Project Dodo it works with: `0.12.0` for NookKit mods. |
| `license` | How others may use it. `CC-BY-4.0` if unsure ([licences](docs/RULES.md#licences)). |
| `thumbnail` | `"thumbnail.png"` if you have one; otherwise remove the line. |
| `homepage` | Optional: a page about your mod (https). |
| `external_url` | Link mods only: the page where the files are (https). |
| `changelog` | Optional: what changed in this version. |
| `files` | Leave it as `[]`. The check in step 6 tells you what to put here. |

Keep the quotes and commas as in the template. Look at [`mods/title-version-note/mod.json`](mods/title-version-note/mod.json)
for a finished one.

## 4. Fork the store

Open <https://github.com/Nycolazs/ProjectDodo-Mods> and click **Fork** (top right), then **Create fork**. You now have
your own copy of the store, at `https://github.com/<your-login>/ProjectDodo-Mods`.

## 5. Upload your folder

1. In **your fork**, click the `mods` folder.
2. Click **Add file → Upload files**.
3. **Drag your mod's folder** (the whole `cozy-greetings` folder) from your computer onto the page. The folders inside
   it come along.
4. Below, write a short message such as "Add cozy-greetings", choose **Commit directly to the main branch**, and click
   **Commit changes**.

Check that the files landed in `mods/cozy-greetings/` (not straight in `mods/`). If a browser uploaded the files
without their folders, use **Add file → Create new file** instead and type the path, for example
`cozy-greetings/NookKit/Message/` before the file's name: typing `/` makes a folder.

## 6. Open the pull request

1. At the top of your fork, click **Contribute → Open pull request**, then **Create pull request**.
2. Fill in the short form (tick the boxes) and click **Create pull request** again.

A check called **Mod check** runs by itself, in about a minute. Click **Details** next to it (or open the
**Checks** tab), then **Summary**, to read the result:

- **✅ Mod check passed**: you're done. Your pull request is **merged by itself** within a few minutes. Luau
  scripts, a `link` mod, a mod being removed and a pull request that changes anything outside `mods/<id>/` wait for a
  maintainer instead: they get the `needs-review` label.
- **❌ Some things need fixing**: the summary says what, in plain words. The first time, it always asks for the
  `files` list: it **prints the exact list to paste** into `mod.json` (every file with its SHA-256 fingerprint).
  In your fork, open `mods/<id>/mod.json`, click the pencil (✏️ Edit), replace `"files": []` with the printed lines,
  and **Commit changes**. The pull request updates by itself and the check runs again.

Once your pull request is merged, within a few minutes your mod gets its zip, its page (an Issue) and its
place in the store. 🎉

## Updating your mod

1. In your fork, first get the store's latest files: on your fork's page click **Sync fork → Update branch**.
2. Change or upload the new files in `mods/<your-id>/` (the pencil to edit, **Add file → Upload files** to replace;
   delete a file with the **⋯** menu → **Delete file**).
3. In `mod.json`, **raise `version`**: `1.0.0` → `1.0.1` for a fix, `1.1.0` for something new, `2.0.0` for a big
   change. Every change needs a higher version, even a typo in the description. Write what changed in `changelog`.
4. Update the `files` list (the check prints it again), then **Contribute → Open pull request** as before.

Only the account in `author.github` (and the `collaborators` you list, by GitHub login) can update a mod. To remove
your mod, delete its folder in a pull request.

## Don't want to make the pull request?

Open an issue with the [**Submit a mod** form](https://github.com/Nycolazs/ProjectDodo-Mods/issues/new?template=submit-mod.yml)
and attach your files: a maintainer makes the pull request in your name. It takes longer.

## With Git and Python (optional)

If you use Git, clone your fork, add `mods/<id>/` and run the same check locally (Python 3.10+, nothing to install):

```sh
python3 tools/store.py check mods/<id>
```

It prints the problems and the `files` list.
