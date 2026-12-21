# Custom Nook's Cranny Hours

Set the opening and closing times of Nook's Cranny in Animal Crossing: New Horizons 3.0.3. The mod supports both shop stages and runs on Project Dodo 0.13.0 with Modkit API 2.

## Install

1. Place this folder in the prepared game folder's `mods` directory, with `main.luau` directly inside it, or import the folder through the launcher's Mods screen.
2. Enable **Custom Nook's Cranny Hours** in the launcher and start the game.
3. Open **F1 → Mods** to change the settings. The launcher also shows them after the script has run once.

| Setting | Default | Description |
| --- | --- | --- |
| Enabled | On | Apply the custom schedule. Turn it off to restore the game's hours, including island ordinances. |
| Opening time | 08:00 | First minute the shop is open, in island time. |
| Closing time | 22:00 | First minute the shop is closed, in island time. |
| Open 24/7 | Off | Keep the shop open around the clock. |

Times use a 24-hour clock and can be set to the minute. **06:00–02:00** opens at 06:00 and closes at 02:00 the following morning. Equal opening and closing times create an empty opening period. Use **Open 24/7** for continuous opening.

The shop uses its regular purchase, sale and closing sequences. When the game displays the opening-hours notice, it shows the custom range. The hot-item board still lists the hot items during business hours. The game's special closures and day-change rules still apply. The mod reads the island clock and uses no ROMFS files.

## Implementation notes

- The original `StructureDoorParam.bcsv` identifies the doors and interior stages for both market levels. `System_Door_Market` and `Obj_Sign` both invoke `EventFlowQueryIsDuringBusinessHours` with `Type = Market`. The Modkit query hook changes only that market type.
- The ACNH 3.0.3 business-hours table at `main+0x407FB5A` starts with Nook's Cranny's 08:00–22:00 record. The original code applies Early Bird and Night Owl to that record. The mod leaves the table in place and forwards to the original code when disabled.
- The native Rcm closing and entrance callbacks at `main+0x2064E38` and `main+0x2065190` use the shared shop-hours predicate at `main+0x27B425C`. The override is scoped to these calls in `IdrMarket01` and `IdrMarket02`. The native closing dialogue and exit are provided by `SNPC_rcm_00_Close`.
- The Modkit message lookup keeps the original localized shop name and replaces the hours line in the three `SYS_Door` schedule messages. Temporary closure messages use their original text.

The native entry points are checked against the local 3.0.3 game binary before any hooks are installed.

[Project Dodo 0.13.0 Modkit source](https://github.com/Nycolazs/ProjectDodo/tree/v0.13.0/modkit)
