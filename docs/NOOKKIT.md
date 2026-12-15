# How to make a NookKit mod

[Português (Brasil)](NOOKKIT.pt-BR.md)

[NookKit](https://github.com/acnhmodding/nookkit) is a mod format for Animal Crossing: New Horizons where a mod is a
set of JSON files that **describe changes** to the game's data: a message's text, a row of a table, a parameter
file. Project Dodo reads these patches when the game starts and applies them **in memory**: the game's files on your
disk never change, and turning the mod off in the launcher undoes it.

Because a patch holds only names and your new values, not the game's files, NookKit mods are what this store is
made for. NookKit's own documentation is the reference for every detail:
<https://github.com/acnhmodding/nookkit>.

## The three kinds of patches

A patch file is one patch (a JSON object) or a list of them. It goes in your mod's `NookKit/<kind>/` folder.

### Message: change a text

`NookKit/Message/<anything>.json`:

```json
[
  {
    "file": "Version",
    "archive": "LayoutMsg",
    "messages": [
      { "label": "0001", "text": { "default": "Project Dodo · 3.0.3", "EUfr": "Project Dodo · 3.0.3" } }
    ]
  }
]
```

- `file`: the message file (MSBT) the text is in, without `.msbt`.
- `archive`: the message archive holding it (`LayoutMsg`, `String`, `TalkSys`…).
- `messages`: each with its `label` and its `text` by language (`USen`, `EUen`, `EUfr`, `JPja`…). `default` is used
  for every language you don't list.
- Text tags are written `{{Tag ...}}`, as in NookKit; `{{{{` is a literal `{{`.
- An optional `"attributes": { "like": "<label>" }` gives a new message the attributes of an existing one.

This is the example mod [`title-version-note`](../mods/title-version-note/).

### Bcsv: change a table row

`NookKit/Bcsv/<anything>.json`:

```json
{
  "file": "SomeTable",
  "rows": [
    { "UniqueID u16": 1234, "SomeValue": 5 }
  ]
}
```

- `file`: the table (the `.bcsv` file's name in `Bcsv/`, without the extension).
- `rows`: each row by its columns. A row with the same key (`UniqueID`, …) as an existing row replaces it; otherwise
  it is added. Columns are named as NookKit names them, or by their hash (`"0xA54F92FD"`); a value is a number, a
  string, or `{"crc32": "..."}` / `{"mmh3": "..."}` for hashed values.
- List only the rows (and columns) you change.

### Pack: change a parameter file

`NookKit/Pack/<anything>.json`:

```json
{ "file": "Param/Some/File.byml", "archive": "StaticParam", "data": { "SomeKey": 1 } }
```

- `archive`: the `.pack` in `Pack/` (without the extension); `file`: the BYML file inside it; `data`: its new
  content, as JSON. The file is replaced whole, so keep Pack patches to small parameter files.

## Where do the names come from?

The file, archive, label, table and column names come from the game's data. You look them up in **your own** copy of
the game with the tools the NookKit community uses (see NookKit's documentation). The store never hosts those files,
and you shouldn't paste whole game files into a patch: only what you change.

## Testing your mod

1. Put your patches in a folder: `my-mod/NookKit/Message/my-patch.json`.
2. In the Project Dodo launcher, open **Mods → Import folder** and pick `my-mod`. It shows a **NookKit** chip.
3. Play. If a patch can't be read, the game's log (in your game folder's `logs/`) says which and why.

When it works, [publish it](../CONTRIBUTING.md).
