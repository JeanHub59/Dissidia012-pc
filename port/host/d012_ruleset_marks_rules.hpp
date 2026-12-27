#pragma once

// The banned marks on Customize's lists: where each list keeps its rows, and
// which part of a row the mark goes with. No guest memory here, so that
// d012_tests can check it. MIT licence; see port/README.md.

#include <array>
#include <cstdint>

namespace d012::ruleset_marks {

inline constexpr int kRows = 9;  // rows shown at once, on all three lists

enum class Kind { Equipment, Accessories, Summons };

// One of Customize's three lists.
struct List {
    Kind kind;
    const char *name;
    std::uint32_t part_table;  // the table its parts are made from: which screen is being opened
    std::uint32_t allowed;     // (Customize, item): 0 when the ruleset bans it
    // The part of a row the mark goes with: the first row's, and how many
    // parts each row has. The equipment's is where the game would put an icon
    // of its own, before the count; an accessory's is its icon, the mark on
    // its corner as on a worn one's; a Summonstone's is its gauge, the mark
    // between it and the count, clear of the longest names.
    int icon, parts_per_row;
    int model;  // the model the icons and the game's mark are looks of
    int look;   // the game's mark, as on the slot of a worn item
    int dx, dy;  // from that part, in PSP pixels
};

inline constexpr std::array<List, 3> kLists{{
    {Kind::Equipment, "equipment", 0x08AEB204u, 0x08AF9D9Cu, 0x4D, 3, 10, 0x4, 0, 0},
    {Kind::Accessories, "accessories", 0x08ADF4F0u, 0x08AF9E00u, 0x61, 4, 10, 0xB, 6, 3},
    {Kind::Summons, "summons", 0x08AEF764u, 0x08AF9E64u, 0x47, 5, 10, 0x10, 26, 0},
}};

// The row that `part` is that part of; -1 when it is no row's.
inline constexpr int row_of(const List &list, int part) {
    const int from = part - list.icon;
    if (from < 0 || from % list.parts_per_row != 0) return -1;
    const int row = from / list.parts_per_row;
    return row < kRows ? row : -1;
}

inline constexpr int kNoItem = 0x7FFF;
// An artifact's row has the game's own icon in the mark's place: the mark goes
// this far left of it.
inline constexpr std::uint32_t kArtifact = 0x3000u;  // of a record's status
inline constexpr int kArtifactIcon = 18;

struct Row {
    int item = kNoItem;
    bool artifact = false;
};

// What is on the list's visible row `row`. `u8`, `u16` and `u32` read from the
// screen's work block at an offset.
template <class U8, class U16, class U32>
Row row_at(Kind kind, int row, U8 u8, U16 u16, U32 u32) {
    if (row < 0 || row >= kRows) return {};
    switch (kind) {
    case Kind::Equipment: {
        // Four tabs, one per slot: each its own order and records.
        const std::uint32_t tab = u32(0x2698u), at = u32(0x25CCu) + static_cast<std::uint32_t>(row);
        if (tab >= 4u || at >= 0x2BFu || at >= u32(0x26A0u + 4u * tab)) return {};
        const std::uint32_t record = u16(0x7EC0u + tab * 0x57Eu + 2u * at);
        if (record >= 0x2BFu) return {};
        const std::uint32_t from = 0x26B8u + tab * 0x15F8u + 8u * record;
        return {static_cast<int>(u16(from)), (u16(from + 2u) & kArtifact) != 0u};
    }
    case Kind::Accessories: {
        const std::uint32_t at = u32(0x1BFCu) + static_cast<std::uint32_t>(row);
        if (at >= 0x282u || at >= u32(0x1CB0u)) return {};
        const std::uint32_t record = u16(0x30C8u + 2u * at);
        return record < 0x282u ? Row{static_cast<int>(u16(0x1CB4u + 8u * record))} : Row{};
    }
    case Kind::Summons: {
        const std::uint32_t at = u32(0x196Cu) + static_cast<std::uint32_t>(row);
        if (at >= 0x40u) return {};
        const std::uint32_t record = u8(0x1D12u + at);
        return record < 0x44u ? Row{static_cast<int>(u16(0x19E0u + 0xCu * record))} : Row{};
    }
    }
    return {};
}

}  // namespace d012::ruleset_marks
