#pragma once

// The battle set-up screens' second Random, "Random (No Ω)": which entries of
// their list of stages it stands beside and chooses from. No guest memory
// here, so that d012_tests can check it. MIT licence; see port/README.md.

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace d012::random_stage {

// The list's entries: 0 Random, 1 to 19 the stages, 20 to 34 the first 15 of
// them again in their Ω forms.
inline constexpr int kRandom = 0;
inline constexpr int kFirstOmega = 20, kLastOmega = 34;
inline constexpr int kGameEntries = 35;
// Ours: past the 63 that the game's 64-bit mask of unlocked stages can give.
inline constexpr int kNoOmega = 64;
inline constexpr std::size_t kListRoom = 64u;  // bytes of a list
inline constexpr const char *kName = "Random (No Ω)";

inline constexpr bool omega(int entry) { return entry >= kFirstOmega && entry <= kLastOmega; }
inline constexpr bool random(int entry) { return entry == kRandom || entry == kNoOmega; }

inline bool offered(std::span<const std::uint8_t> list) {
    return std::find(list.begin(), list.end(), static_cast<std::uint8_t>(kNoOmega)) != list.end();
}

// `list` with ours after Random; as it is when there is nothing to leave out
// (no Ω stage unlocked), nothing left to choose from, or no room.
inline std::vector<std::uint8_t> with_no_omega(std::span<const std::uint8_t> list) {
    std::vector<std::uint8_t> out(list.begin(), list.end());
    const bool any = std::any_of(list.begin(), list.end(), [](std::uint8_t e) { return omega(e); });
    const bool others = std::any_of(list.begin(), list.end(), [](std::uint8_t e) { return !omega(e) && !random(e); });
    if (!any || !others || list.front() != kRandom || offered(list) || list.size() >= kListRoom) return out;
    out.insert(out.begin() + 1, static_cast<std::uint8_t>(kNoOmega));
    return out;
}

// The choice a list remembers is an entry, or kRememberedRandom. Back in an
// online room after a battle the game puts the place there instead, which is
// the same number only without ours in the list: marked, so that the fill can
// tell the two apart.
inline constexpr std::uint8_t kRememberedRandom = 0xFFu;
inline constexpr std::uint8_t kPlaceMark = 0x80u;
inline constexpr bool marked(std::uint8_t remembered) { return remembered >= kPlaceMark && remembered < kPlaceMark + kListRoom; }
inline constexpr std::uint8_t mark_place(std::uint8_t remembered) {
    return remembered < kListRoom ? static_cast<std::uint8_t>(remembered | kPlaceMark) : remembered;
}
// Where a marked choice is in `list`; the game's Random when it is not there.
inline std::size_t marked_place(std::span<const std::uint8_t> list, std::uint8_t remembered) {
    const std::size_t place = remembered & 0x7Fu;
    return place < list.size() ? place : 0u;
}
inline std::uint8_t to_remember(std::span<const std::uint8_t> list, std::size_t place) {
    return place < list.size() && list[place] != kRandom ? list[place] : kRememberedRandom;
}

// What a roll made for the entry at `place` stands for: ours when it is chosen,
// else the game's Random.
inline int random_at(std::span<const std::uint8_t> list, std::size_t place) {
    return place < list.size() && list[place] == kNoOmega ? kNoOmega : kRandom;
}

// The stages that `choice` (Random or ours) chooses from, in the list's order.
inline std::vector<std::uint8_t> pool(std::span<const std::uint8_t> list, int choice) {
    std::vector<std::uint8_t> out;
    for (const std::uint8_t e : list)
        if (!random(e) && !(choice == kNoOmega && omega(e))) out.push_back(e);
    return out;
}

} // namespace d012::random_stage
