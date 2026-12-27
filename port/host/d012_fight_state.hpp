// Whether the pads move the fighters or a menu, told from the game's memory
// alone: what the shared D-pad directions and menu keys go by
// (d012_combo_moves.cpp).
// MIT licence; see port/README.md.
#pragma once

#include "../decomp/guest.h"
#include "../decomp/pad_types.h"
#include "../decomp/replay_types.h"

#include <cstdint>

namespace d012::fight_state {

// The battle overlay is in: two words of battle 0x08B2F2E4 (as d012_battle_video.cpp checks).
inline constexpr gaddr kBattleCode = 0x08B2F2E4u;
// *(battle 0x08B0CF20) + 8: the battle's flow, 0 while they fight (1 to 3 the final blow, ...).
inline constexpr gaddr kFlow = 0x08B0CF20u;
// -> the battle's pause (battle 0x08B1DB00): +0 1 while it is set up, +4 its
// step, 0 while nothing is open: 1 the list, 3 Forfeit's question, 6 the other
// question, 2, 4 and 5 on the way out.
inline constexpr gaddr kPauseObject = 0x08B1FE60u;
// -> the pause of a fight against another copy (FIELD_MODE 5, battle
// 0x08B20BC8), which does not stop: +0 and +4 as above for the way out, and
// from +0xC one part of 0x2C bytes for each side, +0 and +4 the same (battle
// 0x08B20050: 1 the list, 2 Forfeit's question, 3 forfeited).
inline constexpr gaddr kPausePair = 0x08B212E8u;
inline constexpr std::uint32_t kPauseParts = 0xCu, kPausePart = 0x2Cu;
inline constexpr std::uint32_t kFieldSide = 0x54u;  // on FIELD: the side this copy plays
// -> the EX Burst object, and its word that is 0 but while one runs (d012_split_view.cpp).
inline constexpr gaddr kBurstObject = 0x08A405E0u;
inline constexpr std::uint32_t kBurstRunning = 0x278u;

[[nodiscard]] inline bool in_ram(Guest *g, gaddr address, std::uint32_t length) {
    const std::uint32_t offset = (address & 0x1FFFFFFFu) - GUEST_RAM_BASE;
    return address != 0u && offset < g->ram_size && g->ram_size - offset >= length;
}

// Whether a pause, or a part of the pair, is set up and has anything open.
[[nodiscard]] inline bool step_open(Guest *g, gaddr pause) {
    return in_ram(g, pause, 8u) && g_ld8(g, pause) == 1u && g_ld32(g, pause + 4u) != 0u;
}

// Whether `player` (0 this copy's own, 1 the other) has the pause open: its
// list, or a question it asked, whose list is closed again. Not the list's own
// state (FIELD +0x240): that is 0 under "Forfeit this battle?", and in a fight
// against another copy it is one side's list alone. `field` is checked.
[[nodiscard]] inline bool pause_open(Guest *g, gaddr field, int player) {
    if (step_open(g, g_ld32(g, kPauseObject))) return true;
    const gaddr pair = g_ld32(g, kPausePair);
    if (!in_ram(g, pair, kPauseParts + 2u * kPausePart) || g_ld8(g, pair) != 1u) return false;
    if (g_ld32(g, pair + 4u) != 0u) return true;
    const std::uint32_t side = (g_ld32(g, field + kFieldSide) == 1u ? 1u : 0u) ^ (player == 0 ? 0u : 1u);
    return step_open(g, pair + kPauseParts + side * kPausePart);
}

// A fight under way for `player`, where a fighter's own code reads the pad,
// table A's bits included (battle 0x08B36C04 asks for its circle): a battle in
// its phases 2 to 4, its flow at 0 and the player's pause closed. Anything
// else (the screens before and after, the final blow, the pause and its
// questions) is a menu.
[[nodiscard]] inline bool fighting(Guest *g, int player) {
    if (!in_ram(g, kBattleCode, 8u) || g_ld32(g, kBattleCode) != 0x27BDFFF0u ||
        g_ld32(g, kBattleCode + 4u) != 0x2CA60006u)
        return false;
    const gaddr field = g_ld32(g, G_BATTLE);
    if (!in_ram(g, field, kFieldSide + 4u)) return false;
    const std::int32_t phase = static_cast<std::int32_t>(g_ld32(g, field + FIELD_PHASE));
    if (phase < 2 || phase > 4) return false;
    const gaddr flow = g_ld32(g, kFlow);
    return in_ram(g, flow, 12u) && g_ld32(g, flow + 8u) == 0u && !pause_open(g, field, player);
}

// A fight whose fighters the pads move: no EX Burst running, no replay played.
[[nodiscard]] inline bool moves_act(Guest *g, int player) {
    if (!fighting(g, player) || g_ld32s(g, g_ld32(g, G_BATTLE) + FIELD_MODE) == FIELD_MODE_REPLAY) return false;
    const gaddr burst = g_ld32(g, kBurstObject);
    return !in_ram(g, burst, kBurstRunning + 4u) || g_ld32(g, burst + kBurstRunning) == 0u;
}

} // namespace d012::fight_state
