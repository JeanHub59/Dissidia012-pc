# Gamepad buttons

> 12 December 2026. Built: PortableKit patches 0149 and 0150 (`host/input/pad_bindings.*`, the renderer's pad read, the
> Controls page, settings) and the port's prompts (`d012_button_prompts.cpp`, `d012_dialogs.cpp` and the texts that
> name buttons). The plan this follows was approved on 10 December. 13 December: a picture of the pad and of the
> keyboard and mouse on each page (patch 0151, [Pictures](#pictures)). 19 December: a button can be on L2 or R2 and
> on a move at once (patch 0159, [L2 and R2 beside the moves](#l2-and-r2-beside-the-moves)). 22 December: Paradigm Shift, L and R
> together on one button (patch 0164). 27 December: a D-pad direction can be a move's button too (patch 0170,
> [The D-pad beside the moves](#the-d-pad-beside-the-moves)).

Players could rebind every key on the keyboard but none of the gamepad's buttons: the gamepad had only Confirm
button (cross and circle trade places), Swap shoulders and triggers, Trigger point and Right stick, and the port
fixed LT/RT to the BGM selector and R3 to the camera's recentre. The Controls page's Gamepad section now ends with
a **Gamepad buttons** row (Default or Changed) that opens a page of its own, where each of the PSP's controls can be
put on any button of the pad. Back returns to the row. The keyboard's rows moved to a page of their own the same
way, **Keys and mouse buttons** in the Keyboard and mouse section (see the end).

## What can be moved

One row per control, in this order:

| Row | Default | `settings.ini` |
| --- | --- | --- |
| × (confirm), ○ (back), □, △ | A, B, X, Y (bottom, right, left, top) | `input.pad.cross` and so on |
| L, R | LB, RB | `input.pad.l`, `input.pad.r` |
| START, SELECT | Menu, View | `input.pad.start`, `input.pad.select` |
| D-pad up, down, left, right | The D-pad | `input.pad.dpad_up` and so on |
| L2, R2 (BGM menu or battle; R2 has another name with a disc mod on, [below](#l2-and-r2-beside-the-moves)) | LT, RT | `input.pad.l2`, `input.pad.r2` |
| R3 (recentre camera) | Right stick click | `input.pad.r3` |
| Dodge, Dash, EX Mode, Summon, Brave assist, HP assist | None | `input.pad.dodge` and so on |
| Paradigm Shift (L + R) | None | `input.pad.paradigm_shift` |
| Confirm (menus only), Back (menus only) | None | `input.pad.menu_confirm`, `input.pad.menu_back` |
| Reset best combo (Training), also in Training's pause ([training.md](training.md)) | None | `input.pad.training_reset_combo` |

A key can be on Confirm (menus only) or Back (menus only) and on another control at once (see
[keyboard-controls.md](keyboard-controls.md#confirm-and-back-in-the-menus-alone)), but a pad button cannot: choosing
one for either row takes it from the control it was on, as for every other row. The pairs that share a pad button
are L2 or R2, or a D-pad direction, with one of the seven moves or Reset best combo
([below](#which-buttons-can-be-shared)).

The extra buttons are listed only when the game reads them (`GameProfile::extra_buttons`; Dissidia 012 reads L2, R2
and R3, so L3 has no row but is free for any other), with the profile's labels (`GameProfile::extra_labels`, new). The moves
are the keyboard's move rows (`GameProfile::combos`): a pad button bound to one makes the move directly and presses
nothing in the menus, as the key does (patch 0148, [keyboard-controls.md](keyboard-controls.md)): the pad's read asks
`portablekit::combo_buttons()` as the keyboard's does, so the button sends the move's own bit. With
`D012_COMBOS_AS_BUTTONS=1` it presses the two buttons together instead. The two menu rows (18 December) confirm
and go back in the game's menus and on the port's own screens and do nothing in a fight, so a paddle can be a menu
button
([keyboard-controls.md](keyboard-controls.md#confirm-and-back-in-the-menus-alone)).

Any button the pad reports can be used: the four face buttons, LB, RB, LT, RT (past Trigger point), both stick
clicks, the D-pad, Menu and View, and where the pad has them its share or mic button, a PlayStation touchpad's click
and the back paddles (Xbox Elite, DualSense Edge, the Steam Deck's L4, L5, R4, R5 when the game sees the Deck
itself rather than Steam's virtual pad). Not the Guide or PS button, which the system takes. The sticks stay the
sticks.

## Which buttons can be shared

One button on two controls at once, on the gamepad:

| Control | Can share its button with |
| --- | --- |
| L2, R2 | One battle move, or Reset best combo. With a disc mod on, only L2 |
| D-pad directions | One battle move, or Reset best combo: in a fight it is that, everywhere else the D-pad |
| Dodge, Dash, EX Mode, Summon, Brave assist, HP assist, Paradigm Shift | L2, R2 or a D-pad direction. Never each other |
| Reset best combo (Training) | L2, R2 or a D-pad direction |
| ×, ○, □, △, L, R, START, SELECT | Nothing |
| R3 (recentre camera) | Nothing |
| Confirm (menus only), Back (menus only) | Nothing |

**Buttons a control cannot give up.** ×, ○, □, △, L, R, START, SELECT and the four D-pad directions must each keep a
button. A direction shares its button with a move or the reset and keeps it. When any of the others has a single
button, a move or the reset cannot simply take it: give that control another button first. A row that already has a
button of its own trades it for the other on the Gamepad buttons page; Training's pause never trades these, and says
which control has the button. Any other control can be left with none.

**Not usable at all:** the Guide or PS button, and the sticks' directions.

On the keyboard and mouse, the same pairs share a key, and one more: Confirm (menus only) and Back (menus only) can be
on a key any other control has, but not on the same key as each other. On Keys and mouse buttons every other key
moves to the row it is pressed for, and may leave the control it was on with none. Training's pause does not take the
only key of the game's own controls.

`test_control_binding` in `d012_tests` checks every pair of controls against this list.

## Changing a row

Choose a row ("Press a button on the gamepad"), then press the pad button for it:

- A button no control has is **added** to the row. A row holds two buttons; a third replaces the second. This is how
  a back paddle becomes a second × or a dodge. A button only an extra the game does not read had counts as free.
- A button another control has **swaps** with the row's first button: put × on B and ○ goes to A, in one step. So
  every PSP control always has a button, and the game can always be confirmed and paused.
- A row with no button (one of the moves) cannot take a PSP control's only button: the row says "Give SELECT
  another button first" for three seconds. It can take an extra button or a move's, which is then left with none.
- The row's own button: removed if the row has two, otherwise nothing changes. Esc on the keyboard or a mouse click
  also leaves the row as it was.
- L2, R2 or a D-pad direction and a move take no button from each other: the button is added and stays where it was
  ([below](#l2-and-r2-beside-the-moves)).

A trigger counts once it passes Trigger point, unless it was already held when the row was chosen. The press that
chose the button never reaches the menu: the menu ignores the pad until every button is let go.

The rows name the buttons as the pad in use prints them (A, ×, B on a Nintendo pad's bottom button; LB, L1 or L;
LT, L2 or ZL; P1 to P4 on an Xbox Elite, R4, L4, R5, L5 on a Steam Deck), and by the Xbox names with no pad
connected. **Restore control defaults** puts them back, and so does a
**Default buttons** row at the end of the page, which also puts Confirm button and Swap shoulders and triggers
back.

L3 and R3 together still open this menu whatever they are bound to, so the menu can always be reached from the pad.
The menu's own buttons do not move with the rows: only what the game sees does.

## L2 and R2 beside the moves

> 19 December 2026, [issue 40](https://github.com/VCKing101/Dissidia012-pc/issues/40). PortableKit patch 0159
> (`GameProfile::extras_beside_combos` and `extras_beside_combos_note`, `input::extra_beside_combo`, the `sharing`
> of `assign_pad` and `keep_saved_pad`, the pictures) and the port's `d012_profile.cpp`.

A player wanted Dash on RT and RT's BGM switch kept. L2 and R2 work only outside a fight (the loading screen's
music, d012_bgm_playlist.cpp, and the skill pages, d012_skill_pages.cpp), and the moves only in one: they press
nothing in the menus (patch 0148, [keyboard-controls.md](keyboard-controls.md)). So one button can be both:

- Choosing Dash and pressing RT adds RT to Dash and leaves it on R2; choosing R2 and pressing a move's button does
  the same the other way. RT then presses R2 and Dash together: in a fight the game makes the dash, on the loading
  screen the port switches the music.
- Another move takes the button from Dash, as before (two moves never share one), and R2 keeps it. A PSP control
  takes it from both.
- A shared button pressed again on one of its rows leaves that row, even as its only button, so the share is undone
  from either side.
- A shared button is not the row's to give in a trade: a move whose only button is shared cannot take △'s only
  button ("Give △ another button first"), as a move with no button cannot. A move that also has a button of its own trades
  that one.
- R3 (the camera's recentre, which works in a fight) and Confirm (menus only) and Back (menus only) (which work in
  the menus, as L2 and R2 do) share no pad button.

The help of those rows (L2, R2 and the moves) ends "L2 or R2 can share a button or key with a move: in a fight
it makes the move, everywhere else it is L2 or R2." The picture names both controls on the button ("R2 /
Dash"), and lights it when either row is focused. `settings.ini` keeps each row as before
(`input.pad.r2=Right Trigger`, `input.pad.dash=Right Trigger`); a file that gives one button to R2 and two moves
keeps it on R2 and the first move. The keyboard takes the same rule: a key on L2 or R2 can be a move's key too
([keyboard-controls.md](keyboard-controls.md#l2-and-r2-beside-the-moves)).

**With a disc mod on, R2 does not share** (25 December 2026, PortableKit patch 0169): the game then gets R2 too, and
Emendatus uses it in a fight ([disc-mods.md](disc-mods.md#r2-adjacents)). A button on R2 and a move is the move's, and
R2's row reads "Needs a button" ("Needs a key" on the keyboard's page) when it has no other. The saved rows are left as
they are until one of the two is changed, so with the mod off again they share as before. L2 still shares.

Without a disc mod nothing reads L2 or R2 in a fight, so an online battle or a replay plays as it would with the move on a button of
its own (the link and the input records carry the extra buttons as they always have). `<prefix>_NO_EXTRA_BUTTONS=1`
lists no L2 or R2 rows, and then nothing is shared.

How: the profile names the extra buttons that may share (`extras_beside_combos`); `portablekit::binding_sharing()`
adds them, from bit 16, to the combos that share their keys (`sharing_combos()`), and the menu and `settings.ini` pass
that to the binding rules. `input::beside_combo` (`extra_beside_combo` until patch 0170) is the pad's rule; the keyboard's `may_share` takes it in
beside the sharing combos'. The pad's read already pressed every control a held button is on (`read_pad`).

## The D-pad beside the moves

> 27 December 2026. PortableKit patch 0170 (`GameProfile::dpad_beside_combos`, `input::kSharingDpad`,
> `input::PadInput::beside_combos`, `hle_extension::beside_combo_buttons`, interface version 11) and the port's
> `d012_combo_moves.*`, `d012_input.cpp`, `d012_comm_battle.cpp` and `d012_profile.cpp`.

A player on Discord wanted the summon on D-pad right and got "The only button of D-pad right": a move had nothing to
give back for it. Now any of the seven moves (dodge, dash, EX Mode, summon, Brave assist, HP assist and Paradigm
Shift) can be on any of the four directions, by the rules L2 and R2 have: Summon and D-pad right are both on the
button, another move takes it from Summon alone, a PSP control takes it from both, and pressed again on Summon it
leaves Summon. The D-pad's row never loses its only button.

- **In a fight** the button is the move and nothing else. The D-pad turns the camera there (left and right) and
  brings it closer or further (up and down), so without this the summon would also swing the camera. The other
  directions still move it, and so does the right stick.
- **Everywhere else** it is the D-pad: the menus, the pause and its Forfeit question, the loading screen, the world map, the results and a
  replay's viewer.
- An **EX Burst**, whose aim and prompts may take a direction, gets both: the direction, and the move as the buttons
  it stands for (Summon's is R + ○, which a burst takes as ○), as from any other button the move is on.
- A direction that another button or key holds as well (D-pad right on a paddle too, the keyboard's arrow, the touch
  controls, Right stick > D-pad) is still the D-pad's.
- A button held as the fight pauses stays the move's until it is let go, so it does not move the pause's cursor.

With the game's own option that moves the fighter with the D-pad, a direction on a move no longer walks that way.

How: L2 and R2 need nothing more, as the game never sees them. The D-pad it reads itself, so PortableKit's read of
the pad and the keyboard also reports the directions held only by a button or key that a move has too, and the port
takes those out of the button word where it reads the pad, for both players (`combo_moves::fight_buttons`). That is
before the game, the input record and an online battle's other copy get it, so a replay and both copies hold what the
fight saw, and neither the replay's nor the link's format changes. A fight (`d012_fight_state.hpp`) is what the shared
menu keys take for one (phases 2 to 4, flow 0, the player's pause closed) with no EX Burst running (`*0x08A405E0`, `+0x278`) and no replay
playing (mode 9). `D012_TRACE_COMBO_MOVES=1` logs each change ("player 1: D-pad 0x20 left to the moves").

The pause is told by its own step, `+4` of the object at `*0x08B1FE60` (0 nothing open, 1 the list, 3 Forfeit's
question), or of this side's part of the pair at `*0x08B212E8` (from `+0xC`, 0x2C bytes each) in a fight against
another copy. Until 28 December it was the pause list's state (FIELD `+0x240`), which is 0 again under "Forfeit this
battle?": the directions on a move did nothing in that box, and a key on Confirm (menus only) and ○ backed out of it.
Online that list was also only one side's.

**Checked** (27 December, Windows, a scripted pad): PortableKit's input tests put every move on every direction, on the
pad and on the keyboard, and the port's tests cover what a fight and a pause get. In Training: D-pad right held on
Summon left the camera where it was while D-pad left turned it; dodge, dash, Brave assist, EX Mode and Paradigm Shift
were made from the D-pad; held into the pause it did not move the cursor, and pressed again it changed the pause's
rows; the menus from the title to the fight took the shared directions; an EX Burst got the direction. The page added,
moved and saved the buttons, and refused START with the new words. Summon and HP assist reached the game as R + ○ and
L + □, but neither was seen to come out: no summon was equipped, and L + □ on its own buttons did nothing there
either. 28 December, a Quick Battle with a move on every direction: left and right in "Forfeit this battle?", up and
down in the pause, on Opponent Info and in the menu after the battle, left and right on Battle Setup's rows, and back
in the fight each direction the move's again; the port's tests go through every step of both pauses. With main's
Training pause (28 December): rows, values, both Gauges columns and Exit Training from shared directions; Reset best
combo on D-pad left reset in the fight and changed values in the pause (in any other fight that direction stays the
D-pad's, by the tests only). Not run: a saved replay, an online battle, player 2's pad, the world map, a disc mod, Linux, Android, macOS.

## Confirm button and Swap shoulders and triggers

Both stay, as quick switches over the rows: Confirm button trades what the bottom and right buttons do, and Swap
shoulders and triggers what LB and LT, RB and RT do, whatever is on them. The rows show where each control is with
both applied, so they always show what the game gets. Swapping × and ○ on the rows while they are on the bottom and
right buttons is the same as changing Confirm button, and is saved as that, so the menu confirms with the same
button as the game; L and R put on the triggers is saved as Swap shoulders and triggers. Neither switch is changed
when the environment sets it (`<prefix>_PAD_FACE`, `<prefix>_SWAP_TRIGGERS`).

`settings.ini` keeps the rows as they are before the two switches, and only once one differs from the default
(then all of them): a file without them plays as before. Button names are positions, so a layout works on any pad:
`South`, `East`, `West`, `North`, `Left Shoulder`, `Right Shoulder`, `Left Trigger`, `Right Trigger`, `Left Stick`,
`Right Stick`, `D-pad Up` (and the others), `Start`, `Back`, `Misc`, `Touchpad`, `Right Paddle 1`, `Left Paddle 1`,
`Right Paddle 2`, `Left Paddle 2`, `none`. Two buttons are written as the keyboard's are:
`input.pad.cross=South / Right Paddle 1`. A file that gives one button to two rows keeps it on the first in the
order above; a row the file does not hold keeps its default unless a saved row took that button.

## Prompts

The game's symbols follow the rows: each PSP button is drawn as the pad button now on it (the first, if two).

- A face button as before, in the pad's style.
- A shoulder, trigger, stick click or paddle as the game's silver key with its name (RB, L1, ZR, RS, P1, R4).
- Menu and View (Options, Share, + and −) in the START and SELECT pills as before.
- A D-pad direction as an arrow on the silver key.
- In a place of another shape (△ on RB in a round button's place, START on a paddle in the MANUAL badge), the way the
  keyboard style already fits a key into a round button's place.

The game's own D-pad symbol stays a D-pad. The PSP style still draws the PSP's symbols, and the keyboard style is
not changed. The port's own texts that name buttons follow the rows too, through PortableKit's
`input::pad_button_name(kind, button)` and the port's `prompt_button_name`: the BGM selector's hints (with L2 on a
paddle and R2 on RB, "P3/RB BGM"), the message, save and keyboard screens' OK and Back, Training's labels, tabs and
input display, the Jecht timing lines and the skill pages' L2/R2. A face button another control now holds is drawn
by position in the PlayStation style, so Training never shows two controls with one shape.

## Pages of their own

> 12 December 2026, PortableKit patch 0150.

Together the pad's and the keyboard's rows made the Controls page about fifty rows long, so each is a page of its
own, opened from a row as the Cheats page's PPSSPP cheat file is:

- **Gamepad buttons**, the last row of the Gamepad section, says Default or Changed and opens the pad's rows and
  Default buttons.
- **Keys and mouse buttons**, after the mouse rows of the Keyboard and mouse section, says Default or Changed and
  opens the keyboard's rows, the Esc and F3 lines, a new **Default keys** row (every key and mouse button back, the
  rest of the page as it was) and **Use the classic keyboard layout**, which was at the foot of the Controls page.

On either page Back (B, ○ or Esc) returns to the row that opened it, and the footer says Back rather than Pause
menu; the same now goes for the other pages opened from a row (the font list, texture packs, the cheat file, save
import and export). Back while a row waits for a button or key does not leave: the press goes to the row.
`Menu::gamepad_buttons` and `Menu::key_bindings` are the two pages, `pad_page_open_` and `key_page_open_` their
state; Restore control defaults stays on the Controls page.

## Pictures

> 13 December 2026, PortableKit patch 0151.

Each page shows what it binds as a picture above or beside its rows, so a player can see where a control is without
reading every row:

- **Gamepad buttons**: the pad in use, its own shape: an Xbox pad, a DualSense, a Nintendo pad (the Xbox shape with
  −, + and the capture button) or a Steam Deck. Each button is named with the control on it (or a dash), the names
  above the pad for the middle buttons and beside it for the rest. The focused row's buttons are lit in the menu's
  accent, a button held on the pad lights too, and while a row waits for a button its buttons blink. Paddles, the
  touchpad, the share or mic button are drawn on every pad, so a binding to one is always visible.
- **Keys and mouse buttons**: the keyboard (the main keys, the arrows and the block above them) with each key's
  control written on it, and a mouse with its five buttons and the wheel. The focused row's keys are lit; the mouse
  sits beside the keyboard when there is room, under it when not.

Where the side panel is shown the picture is in it, under the row's description; in a narrow window or the classic
menu it stays above the rows and does not scroll with them. A row of names too wide for the room above or below the
pad moves outside the pad, a line further out.

The Xbox and DualSense shapes are traced from the line drawings in [Xelu's FREE Controllers & Keyboard
PROMPTS](https://thoseawesomeguys.com/prompts/) (CC0), with the console makers' logos left out; PortableKit's
`docs/SOURCE_PROVENANCE.md` credits the pack and says how they were traced (`tools/trace_pad_art.py`, into
`host/ui/pad_art.inc`). The Steam Deck and the buttons the drawings lack are drawn in code to match. The pictures are
`host/ui/binding_pictures.*`, game-neutral: they take the bindings, the pad in use and the rows' short names.

## Player 2

Player 2's pad uses the same rows, as it uses Confirm button and Swap shoulders and triggers. A layout of its own for
player 2 can come later if players ask for it; it would be a second set of `input.pad2.*` rows on the same page.

## Not in this

The sticks (a stick as the D-pad is already Right stick > D-pad), turbo or hold-to-repeat, a layout per mode, the
menu's own buttons, the Guide button, and analog triggers as anything but a press.

## How it is built

PortableKit, nothing of the game's in `host/`:

- `host/input/pad_bindings.*` (no SDL): `PadButton`, the pad's buttons by position; their settings names
  (`pad_button_key`, `format_pad`, `parse_pad`); the default rows from the profile's extra buttons
  (`default_pad_bindings`); the rules above (`assign_pad`, returning a `PadBindResult`); the two switches as
  involutions over the rows (`with_switches`, `switched_set`); `face_traded` and `triggers_traded`, which the menu
  turns into the switches; and `read_pad`, which turns the held pad buttons into the game's buttons, extra buttons
  and combos. `host/input/pad_sdl.hpp` maps `PadButton` to and from SDL's gamepad buttons.
- The renderer's `read_gamepad` reads every button (and both triggers past Trigger point), applies the switches and
  a trigger profile as before, then asks the rows. A tilting game's Jump button keeps working as before.
- Settings `input.pad.*`, written only when they differ from the defaults. `<prefix>_TRACE_PAD` logs the rows as the
  game gets them at load (`[pad] gamepad: cross=South* ...`, `*` for a default). `<prefix>_NO_PAD_BUTTONS=1` plays
  with the usual layout whatever the file says, leaves the file's rows as they are and greys out the section.
- The Controls page's Gamepad buttons page (`Menu::gamepad_buttons`) and the capture of a pad button or trigger in `ui/layer.cpp`
  (`begin_pad_capture`, `take_captured_pad`).
- `ButtonPrompts::pad` (the pad button on each of the PSP's eight buttons) and `ButtonPrompts::extras` (L2, R2, L3,
  R3), and `pad_button_name(kind, button)`; the fields the port read before (`cross`, `circle`, `l_r_on_triggers` ...)
  stay, worked out from the rows. `menu_look.cpp`'s preview draws a moved face control as a key with its name.
- Tests in `tests/input_tests.cpp` (defaults, the read, names, a saved file, every rule of `assign_pad`, the prompts,
  L2 and R2 beside the moves) and `tests/settings_defaults_tests.cpp`.

The port: `extra_labels` in `d012_profile.cpp`, the prompt drawing for any button in any place
(`d012_button_prompts.cpp`: `pad_cap`, the face, plain, shoulder and letters slots), `symbol_at` in
`d012_dialogs.cpp`, and the texts listed above.

## Checked

- PortableKit's tests (`tools\port\pk_ctest.cmd`) and the port's `d012_tests`.
- In the game, on test data (`build/port/data-padbind-*`, copies of `data-training-pristine`), with the script's
  virtual pad (`D012_INPUT_LIVE`) and `D012_TRACE_PAD`, each capture looked at:
  - Default layout: B on × trades × and ○ in one step and turns Confirm button to Right; the file then holds only
    `input.confirm=east`; the press does not reach the menu.
  - A saved layout (△ on RB, R on Y, START on Right Paddle 1, L2 on Left Paddle 1, Dodge on Left Paddle 2): the
    trace shows it; Player Select draws Customization as an RB key; Left Paddle 2 sends R + × (0x4200), Y sends R,
    RB sends △, Left Paddle 1 sends L2; the paddle opens Training's pause; the MANUAL badge reads P1.
  - In the menu: × put on RB (△ took A), saved as `cross=Right Shoulder`, `triangle=South`; the RB press did not
    switch the menu's tabs; Training's pause then reads "RB Choose / B Close"; a fight entered with RB.
  - A refused button ("The only button of SELECT" on Dash), Esc leaving a row as it was without closing the menu.
  - Swap shoulders and triggers over the layout: the rows read × RT, L LT, R Y, R2 RB; the BGM selector's hint reads
    "P3/RB BGM"; Opponent Info's page arrows LT and Y, NEXT on RT.
  - Default buttons: every row back, `input.pad.*` gone from the file, Confirm button bottom, Swap off.
  - PlayStation style with L on □'s button and □ on L1: Player Select's Look drawn as an L1 key, "A L1 attack can win
    it!" in battle, Training's pause tabs as the □ shape (L, on the left button) and R1.
  - `D012_NO_PAD_BUTTONS=1` with that saved layout: the trace shows every default, the section is greyed out ("Set
    by D012_NO_PAD_BUTTONS") and does nothing when chosen, and the file's rows are kept.

Pages of their own (patch 0150), on a saved layout, each capture looked at: the Controls page's Gamepad buttons row
reads Changed and opens the page at the top with × focused and "B Back" in the footer; Esc while Dash waits for a
button leaves Dash as it was and stays on the page; B returns to the row, the footer then "Pause menu". Keys and
mouse buttons, opened from the scrolled foot of the Controls page, opens at its heading with Move forward focused;
Esc while a row waits for a key cancels and stays; F added to Move forward reads "W / F" and Esc returns to the row,
then Changed; Default keys puts F back on ○ and the row reads Default; the page ends with the Esc and F3 lines,
Default keys and Use the classic keyboard layout.

Pictures (patch 0151), each capture looked at, in a 1920 × 1088 window and a 1440 × 816 one and in the classic
menu: the Xbox pad with × lit on A and L on LB, View SELECT and Menu START above the pad, Share and Touchpad
below; the PlayStation, Nintendo and Steam Deck pictures through a temporary switch of the pad kind (removed before
the commit), each with its own names (L1, ZL, L4, Quick access, Mic); the keyboard with W lit for Move forward and
the mouse beside it; the classic menu's picture fixed above the rows, with Share and Touchpad moved under the pad.

On main after the merge with patch 0148 (13 December), on the saved layout: Dodge on Left Paddle 2 sends the
move's own bit (0x4000000, where the branch sent R + × as 0x4200) and Jecht dodges in Training (motion 400, back to
idle 43 reads later); the same paddle in Training's pause leaves the pause open on Return to Game; the Gamepad
buttons page and its picture open as before, beside main's Stick camera speed and Mouse turn limit rows.

L2 and R2 beside the moves (19 December, patch 0159), on Windows with the clang build and the USA disc, the script's
virtual pad and keyboard, `D012_TRACE_PAD` and `D012_TRACE_COMBO_MOVES`, on copies of `data-training-pristine`,
each capture looked at:

- Gamepad buttons: the Dash row's help ends with the new sentence; Dash chosen and RT pulled gave Dash RT and left
  R2 on RT, the picture naming RT "R2 / Dash"; `settings.ini` then held `input.pad.dash=Right Trigger` and
  `input.pad.r2=Right Trigger`.
- RT on Player Select did nothing (no `[move]` line). On the loading screen RT switched the music to BGM focus and
  back (`[playlist] focus: BGM ...`, `focus: menu`), with no `[move]` line.
- In a Quick Battle (Lightning against Lightning), RT made Lightning dash: `[move] pressed ra=08B30D48
  mask=00000080:00000000`, the dash's own query (the same as R + △, [keyboard-controls.md](keyboard-controls.md)).
- Keys and mouse buttons: 3 (R2's key) given to Dash read "R / 3", kept `input.bind.r2=3`, and the keyboard picture
  lit 3 as Dash. On the loading screen 3 switched the music focus; in the fight it dashed (the same `[move]` line).
- A file holding only `input.pad.dash=Right Trigger`: the trace read `r2=Right Trigger*` (the default, kept) and
  `dash=Right Trigger`. RT pressed again on Dash left Dash with None and R2 with RT, and the file went back to no
  `input.pad` rows (all default).
- PortableKit's tests (`test_extras_beside_combos`: the rule, the keyboard's assign and saved file, every pad case
  above, refusals and trades, R3 and a menu combo left out, the saved file) and the port's `d012_tests`.

Not checked for it: a real pad's analog trigger (the virtual pad's axis only), the other five moves and L2 (the same
code as Dash and R2), the skill pages' L2/R2 with a move on the button, online and replays, player 2, the Steam
Deck, Linux, Android.

Not checked here: a real pad's paddles, touchpad and share button (the virtual pad has them, a real one is the
owner's), analog triggers bound to a face control on a real pad, the Nintendo style in the game, the Steam Deck,
Linux, Android. The pictures with a real PlayStation, Nintendo or Steam Deck pad connected (only the switch above),
or on a phone's screen.

The Controls page's side panel heading has no △ in its font, so "Dash (R + △)" there reads "R + ?" (the keyboard's
rows have the same); the row itself shows it.
