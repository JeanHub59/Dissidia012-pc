# Random (No Ω)

> 26 December 2026; online rooms 27 December. `port/host/d012_random_stage.cpp`, rules and tests in
> `d012_random_stage_rules.hpp`. USA disc; the European disc has the same code.

The **Stage** row of the battle set-up has a second Random after the game's own: **Random (No Ω)** picks any stage you
have unlocked except the Ω ones. **Random** picks from all of them, as before.

- **Where:** Quick Battle, Player vs Player on one screen and Training, 1-on-1 and Party (each fight's own Stage), and
  Training's Battle Setup tab.
- **Online too:** 1-on-1, Party and Group Battle. The host chooses it like any stage, everyone in the room sees it, and the
  host's copy picks the stage for all.
- **Only with an Ω stage unlocked.** Before that it would do the same as Random, so it is not on the list.
- It shows Random's picture, and the stage is chosen when the battle starts.

## How it works

The set-up screen keeps a list of entries, a byte each: 0 Random, 1 to 19 the stages, 20 to 34 their Ω forms. The port
puts entry 64 after Random once the game has filled the list (menu `0x08AB0CC8`, and `0x08AB1030` when the 1-on-1 screen
fills its stages again for the opponent). 64 is past what the game's 64-bit mask of unlocked stages can give.

| Game function | What the port changes |
| --- | --- |
| menu `0x08AB1510`: the chosen stage's id | Rolls for both Randoms, with the game's own random numbers. The game's roll takes any place after the first, which would be ours too |
| menu `0x08AB1C24`: a random entry | The same |
| menu `0x08AB1748`: the chosen entry, for its picture | Random's for ours |
| menu `0x08AB0E30`: fills a room's lists | Ours goes in, as offline |
| menu `0x08AA276C`, `0x08AA21F4`: put the choices back when a set-up opens again | After a room's battle, marks them as places (below) |
| main `0x0887B3EC`: a text from its number | Number `0x6FFF`, which the game does not have, is our name |

An entry's name is found through a table of 35 rows (menu `0x08AB21A0`) with other data after it, so the pointer to it
(`0x08AB2344`) is led to a longer copy at `0x08803000`, below the game's program. If a disc mod has changed that table,
the list stays the game's.

## In a room

- **Everyone has the same list.** The game fills a room's list with every stage that any of its players has unlocked,
  from what each copy sends. So if one player has an Ω stage, ours is on every copy's list.
- **The host sends the place in the list**, not the entry, so a copy without ours would show the wrong stage. Players
  who meet are on the same version: the public server keeps versions apart, and a battle does not start between copies
  that differ.
- **The stage is rolled by the host.** It rolls one entry for each fight ahead of the battle (`0x08AB1C24`), and
  `0x08AB78E8` sends the stage of it where the entry chosen is 0. Ours counts as 0 there (`0x08AB1748`), and the roll
  leaves the Ω stages out.
- **Back in the room after a battle**, the game puts the *place* chosen into the field that holds the last *entry*
  (+0x1584). These are the same number in the game's own list, but not once ours is in: every stage would come back one
  further on. The port adds 0x80 to it there, and the next fill reads it as a place. Main `0x09B6F2A4` bit 0 says the
  set-up was opened again after a room's battle; offline the same function puts an entry back, which is left alone.
