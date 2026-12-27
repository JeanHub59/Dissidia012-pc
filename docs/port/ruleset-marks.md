# Banned marks on Customize's lists

> 27 December 2026. `port/host/d012_ruleset_marks.cpp`, rules and tests in `d012_ruleset_marks_rules.hpp`. USA disc;
> the European disc and disc mods were not run.

A ruleset (Data Config > Original Rules, or one of the five presets) can ban equipment, accessories and Summonstones.
The game marks a banned one only once it is worn. The lists you choose from showed nothing, so you had to equip a thing
to find out. Now every banned row of the three lists has the game's own mark, the small sword with a red X, or the red
stone with an X for Summonstones.

- **Where:** Customize's Equipment, Accessories and Summons lists, Set reserves included, when you open Customize from a
  battle's set-up screen with **Rules** chosen: Triangle there, 1-on-1 and Party (on a fight's row; the game shows no
  prompt for it in Party).
- **Not from character select:** the rules are chosen after that, and the game opens Customize there without any. The
  worn slots show no marks there either.
- Banned things can still be chosen, as before. The battle takes them off, as before.
- An equipment row that is an artifact has the game's icon where the mark goes, so there the mark is to its left.
  **Read, not seen**: the test save has no artifacts.

`D012_NO_RULESET_MARKS=1` turns it off. `D012_TRACE_RULESET_MARKS=1` logs the lists opened and closed and each row
that changes.

## How it works

How rulesets work in the game is in [docs/research/rulesets.md](../research/rulesets.md).

The three screens each make their parts from a table, and the row icons and the worn slots' marks are looks of one
model. The port makes one more part a row from that model, just before the screen makes its own: parts made first are
drawn last, so the marks are over the row. The game frees a model's parts with the model, so ours go with the screen.

Each mark then follows a part its row already has:

| List | The row's part | The mark |
| --- | --- | --- |
| Equipment | `0x4D` + 3 a row, the place for an artifact's icon | Look 4, there, before the count |
| Accessories | `0x61` + 4 a row, the accessory's icon | Look 0xB, on its corner as on a worn slot |
| Summons | `0x47` + 5 a row, the gauge | Look 0x10, between the gauge and the count |

| Game function (main) | What the port does |
| --- | --- |
| `0x088D3B88`: parts made from a table | Makes the nine marks when the table is one of the three screens' |
| `0x088D3CF0`: a list of parts drawn and attached | For each row in the list: banned or not, and the mark put in place |
| `0x088D3F00`: attached again, as rows move | The mark moved with its row |
| `0x088D3E40`, `0x088D3EA0`: a list shown, hidden | The marks with it |
| `0x088D3A04`: a screen's models freed | The marks forgotten |

The lists' own painters (menu `0x08AE8758`, `0x08ADD910`, `0x08AEDBE8`) and their icon functions are partly called from
inside their own recompiled unit, where an override does not run. These main functions are always called from the menu
overlay, so no draw is missed. The local versus menu already overrides four of them, and calls this file's functions
from its own (`d012_versus_menu.cpp`); with versus and Training both off this file overrides them itself.

## Checked

In the Windows build, driven by script with a scratch save, every picture looked at:

- a ruleset with three weapons, two accessories and two Summonstones banned: those rows and no others, on all three lists;
- Off. (Skill), which bans everything: every row, and the worn slots agree;
- no ruleset: no marks;
- the cursor on a marked row, scrolling, the sort menu, another equipment slot, Set reserves, leaving and opening the
  lists again, and all of it after a battle;
- a banned accessory put on from the list: it goes on, and the worn slot's mark is the same;
- a Party fighter's equipment and accessories, with the rules on that fight only;
- Customize from character select, after the lists had shown marks: none;
- local versus and Training off, and the marks turned off.

Not run: an artifact's row, player 2's Customize, online rooms, Linux, the Deck, Android and macOS.
