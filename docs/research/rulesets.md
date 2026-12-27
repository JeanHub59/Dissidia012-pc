# Rulesets ("Original Rules")

How the game keeps a ruleset, checks it and shows it. Read from the Ghidra pseudocode of the USA disc (`ULUS10566`)
in December 2026; **seen** marks what was also seen in the running game. Addresses below `0x089DD4C0` are in main, from
there on in the menu overlay.

## For the player (**seen**)

- **Data Config > Original Rules**: five of your own (My Rules) and five presets that cannot be altered: Official,
  Off. (Skill), EX-Centric, AST-Centric and BRV-Centric.
- A ruleset has five pages: battle values (Initial Stage Bravery, EX Core Appearance Rate and so on), equipment,
  accessories, Summonstones, and "etc" (Calendar Bonus, Artifacts).
- On the ban pages a banned row is greyed, and Square turns all of them off or on.
- A battle's set-up screen chooses one on its **Rules** row; L shows it. When what you wear breaks it, a small sword with
  a red X is under your name.

## The data

A ruleset is `0x154` bytes:

| Offset | What |
| --- | --- |
| `+0x00` | Name, `0x1A` bytes |
| `+0x1A` | 21 signed 16-bit battle values |
| `+0x44` | The bans, `0x10C` bytes |
| `+0x150` | A word that is 0 when there is no ruleset |

The bans:

| Offset | What |
| --- | --- |
| `+0x00` | Flags; bit 2 bans artifacts |
| `+0x04` | 32 words, a bit for each piece of equipment |
| `+0x84` | 32 words, a bit for each accessory |
| `+0x104` | 2 words, a bit for each Summonstone |

A bit set is a ban.

## The checks

All return 1 for allowed and 0 for banned.

| On the bans | On a ruleset | What |
| --- | --- | --- |
| `0x088C53A0` | `0x0892A13C` | Clear |
| - | `0x0892A1E0` | Is there one |
| `0x088C53FC` | `0x0892A200` | Equipment. An artifact (`0x088C7F78` gives 1) is checked by the flag |
| `0x088C54BC` | `0x0892A21C` | Accessory |
| `0x088C5534` | `0x0892A238` | Summonstone |

- `0x0892A424` (ruleset, set): 1 when any of a set's 4 pieces of equipment, 10 accessories (`+0xA2`) or its Summonstone
  (`+0xBA`) is banned. The set-up screen's own mark is from it (menu `0x08AA4304`).
- `0x088FB5D0` takes banned things off both sides' sets as a battle is set up.

## In Customize

Customize works with a copy of one ruleset at `0x09B6CE90`, filled as it opens (menu `0x08AF2D08`, last argument the
ruleset or 0). Its checks return allowed when there is none: `0x08AF9D9C` equipment, `0x08AF9E00` accessories,
`0x08AF9E64` Summonstones.

Who opens it decides whether there is one:

| Opened from | Ruleset |
| --- | --- |
| The set-up screen, 1-on-1 (menu `0x08A9E5E0`) | The one on the Rules row |
| The set-up screen, Party (menu `0x08A9F190`, `0x08A9F904`), Triangle on a fight's row (**seen**) | The fights' together (menu `0x08AB1A78`) |
| Character select, and everywhere else | None |

The equipment and accessory lists work out each row's status as they fill (menu `0x08AE4C18`, `0x08ADA888`): bit 1 new,
bit 2 banned. The game keeps bit 2 on the rows but draws it only on the worn slots: equipment `0x08AE4F50`, accessories
`0x08ADACE0`. The worn Summonstone is checked as it is drawn (`0x08AEE128`).

### The three lists

Nine rows are shown at once. Offsets are in the screen's work block, whose address is in its object:

| | Equipment | Accessories | Summons |
| --- | --- | --- | --- |
| Work block at object | `+0xA690` | `+0x46AC` | `+0x23F0` |
| Painter | `0x08AE8758` | `0x08ADD910` | `0x08AEDBE8` |
| Records | `+0x26B8` + tab * `0x15F8`, 8 bytes each | `+0x1CB4`, 8 bytes each | `+0x19E0`, `0xC` bytes each |
| Order (record numbers) | u16 `+0x7EC0` + tab * `0x57E` | u16 `+0x30C8` | u8 `+0x1D12` |
| Rows in the list | `+0x26A0` + tab * 4 | `+0x1CB0` | - |
| First row shown | `+0x25CC` | `+0x1BFC` | `+0x196C` |
| Cursor | `+0x25C0` | `+0x1BF0` | `+0x1960` |
| Parts' table | `0x08AEB204` | `0x08ADF4F0` | `0x08AEF764` |

A record starts with the item (u16, `0x7FFF` none) and its status (u16). Equipment's status has `0x1000` or `0x2000` for
an artifact. The equipment tab, one per slot, is at `+0x2698`.

The port's marks on these lists: [docs/port/ruleset-marks.md](../port/ruleset-marks.md).
