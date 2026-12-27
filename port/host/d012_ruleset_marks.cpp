// The ruleset's banned mark on Customize's lists (docs/port/ruleset-marks.md).
//
// With a ruleset chosen for the battle, the game marks what it bans only once
// it is worn: on the worn slots of Equipment and Accessories, and on the worn
// Summonstone. The lists to choose from show nothing. This puts the same mark
// of the game's on every banned row of the three lists. Banned things can
// still be chosen, as before.
//
// How (docs/research/rulesets.md):
//
//   - each list screen makes its parts from a table (main 0x088D3B88), the
//     row icons and the worn slots' marks all being looks of one model. One
//     more part a row is made from that model just before the screen's own,
//     which puts it over them, and goes with the model when the screen frees
//     its models (0x088D3A04);
//   - every draw of a row attaches its icons to the row through a list of
//     parts (0x088D3CF0), and each frame that moves the rows attaches them
//     again (0x088D3F00). The mark goes with one of the row's own parts, in
//     the same calls; rows are hidden and shown through lists too (0x088D3EA0,
//     0x088D3E40);
//   - whether a row is banned is the game's own check for the worn ones
//     (menu 0x08AF9D9C, 0x08AF9E00, 0x08AF9E64), which looks at the ruleset
//     Customize was opened with: none when it was not opened from a battle's
//     set-up, and then nothing is marked.
//
// All of these are in main and called from the menu overlay, so the
// overrides see every call (the lists' own painters are called inside their
// unit, which an override does not see).
//
// D012_NO_RULESET_MARKS=1 turns it off; D012_TRACE_RULESET_MARKS=1 logs it.
//
// MIT licence; see port/README.md.

#include "d012_ruleset_marks.hpp"

#include "d012_ruleset_marks_rules.hpp"
#include "d012_training.hpp"
#include "d012_versus.hpp"

#include <array>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>

namespace d012::ruleset_marks {
namespace {

// main: parts by id in an array, made from and placed by tables
constexpr std::uint32_t kMakeParts = 0x088D3B88u;   // (models, parts, table, 0, count)
constexpr std::uint32_t kDrawList = 0x088D3CF0u;    // (models, parts, list): looks set, parts attached
constexpr std::uint32_t kPlaceList = 0x088D3F00u;   // (models, parts, list): parts attached again
constexpr std::uint32_t kShowList = 0x088D3E40u, kHideList = 0x088D3EA0u;  // (models, parts, list)
constexpr std::uint32_t kFreeModels = 0x088D3A04u;  // (models)
constexpr std::uint32_t kNewPart = 0x088DAA68u;     // (model): a part of it, hidden
constexpr std::uint32_t kLook = 0x088D9F5Cu;        // (part, look, 1)
constexpr std::uint32_t kPartHide = 0x088D9CFCu;
constexpr std::uint32_t kLocator = 0x088DA0A8u;     // (part, place, &matrix 0x40, &colour)
constexpr std::uint32_t kPartMatrix = 0x088D9B84u, kPartColour = 0x088D9AF4u;  // (part, &...)
// menu overlay
constexpr std::uint32_t kCustomize = 0x08B01CF8u;   // -> Customize
// A list of parts: entries of four u16 (part, look, the part it is on, the
// place on that part), 0xFFFF ending it.
constexpr std::uint32_t kEntry = 8u;
constexpr std::uint32_t kEnd = 0xFFFFu, kNone = 0xFFFFu;
constexpr std::uint32_t kMostEntries = 64u;

struct Screen {
    std::uint32_t models = 0, parts = 0;  // 0: the list is not open
    std::array<std::uint32_t, kRows> marks{};
    std::array<bool, kRows> banned{}, artifact{};
};

struct State {
    bool enabled = false, trace = false;
    std::array<Screen, kLists.size()> screens;
};

State &state() {
    static State s;
    return s;
}

bool flag(const char *name) {
    const char *value = std::getenv(name);
    return value != nullptr && *value != '\0' && std::strcmp(value, "0") != 0;
}

std::uint32_t u16(Guest *g, std::uint32_t a) { return static_cast<std::uint16_t>(g_ld16s(g, a)); }

void original(Guest *g, std::uint32_t address, const decomp::CallState &in, GuestRegs &out) {
    GuestRegs regs{};
    for (int i = 0; i < 8; ++i) regs.a[i] = in.gpr[4 + i];
    for (int i = 0; i < 4; ++i) regs.f[i] = in.fpr[12 + i];
    decomp::call_original(g, address, regs);
    out.v0 = regs.v0;
    out.v1 = regs.v1;
}

Row what_is_on(Guest *g, const List &list, const Screen &screen, int row) {
    const std::uint32_t work = screen.models;  // the work block starts with the models
    return row_at(
        list.kind, row, [&](std::uint32_t at) { return static_cast<std::uint32_t>(g_ld8(g, work + at)); },
        [&](std::uint32_t at) { return u16(g, work + at); }, [&](std::uint32_t at) { return g_ld32(g, work + at); });
}

bool banned(Guest *g, const List &list, int item) {
    if (item == kNoItem) return false;
    return g_call2(g, list.allowed, g_ld32(g, kCustomize), static_cast<std::uint32_t>(item)) == 0u;
}

// The mark beside the row's own part, which is on part `on` at its `place`.
void put(Guest *g, const List &list, const Screen &screen, int row, std::uint32_t on, std::uint32_t place) {
    const std::uint32_t part = g_ld32(g, screen.parts + 4u * on);
    if (part == 0u) return;
    const std::uint32_t kept = g->sp;
    const std::uint32_t matrix = g_push(g, 0x60u) + 0x10u, colour = matrix + 0x40u;
    g_st32(g, colour, 0u);
    g_call4(g, kLocator, part, place, matrix, colour);
    float x, y;
    std::memcpy(&x, g_ptr(g, matrix + 0x30u, 4u), 4u);
    std::memcpy(&y, g_ptr(g, matrix + 0x34u, 4u), 4u);
    g_stf(g, matrix + 0x30u, x + static_cast<float>(list.dx - (screen.artifact[row] ? kArtifactIcon : 0)));
    g_stf(g, matrix + 0x34u, y + static_cast<float>(list.dy));
    g_call2(g, kPartMatrix, screen.marks[row], matrix);
    g_call2(g, kPartColour, screen.marks[row], colour);
    g->sp = kept;
}

// What a list of parts did to the rows' own parts, done to their marks.
enum class Done { Drawn, Placed, Shown, Hidden };

void follow(Guest *g, const decomp::CallState &in, Done done) {
    const std::uint32_t parts = in.gpr[5];
    for (std::size_t i = 0; i < kLists.size(); ++i) {
        const List &list = kLists[i];
        Screen &screen = state().screens[i];
        if (screen.parts == 0u || screen.parts != parts) continue;
        std::uint32_t entry = in.gpr[6];
        for (std::uint32_t n = 0; n < kMostEntries && u16(g, entry) != kEnd; ++n, entry += kEntry) {
            const int row = row_of(list, static_cast<int>(u16(g, entry)));
            if (row < 0) continue;
            const std::uint32_t mark = screen.marks[row], on = u16(g, entry + 4u), place = u16(g, entry + 6u);
            if (done == Done::Hidden) {
                g_call1(g, kPartHide, mark);
                continue;
            }
            if (done != Done::Placed) {
                const Row what = what_is_on(g, list, screen, row);
                const bool now = banned(g, list, what.item);
                if (state().trace && now != screen.banned[row])
                    std::cout << "[ruleset-marks] " << list.name << " row " << row << (now ? ": banned" : ": allowed")
                              << std::endl;
                screen.banned[row] = now;
                screen.artifact[row] = what.artifact;
                if (now) g_call3(g, kLook, mark, static_cast<std::uint32_t>(list.look), 1u);
                else g_call1(g, kPartHide, mark);
            }
            if (!screen.banned[row]) continue;
            if (on != kNone) put(g, list, screen, row, on, place);
            else g_call1(g, kPartHide, mark);  // the game put nothing there to go with
        }
    }
}

void run_make_parts(Guest *g, const decomp::CallState &in, GuestRegs &out) {
    parts_made(g, in);
    original(g, kMakeParts, in, out);
}

void run_draw_list(Guest *g, const decomp::CallState &in, GuestRegs &out) {
    original(g, kDrawList, in, out);
    list_drawn(g, in);
}

void run_place_list(Guest *g, const decomp::CallState &in, GuestRegs &out) {
    original(g, kPlaceList, in, out);
    list_placed(g, in);
}

void run_show_list(Guest *g, const decomp::CallState &in, GuestRegs &out) {
    original(g, kShowList, in, out);
    follow(g, in, Done::Shown);
}

void run_hide_list(Guest *g, const decomp::CallState &in, GuestRegs &out) {
    original(g, kHideList, in, out);
    follow(g, in, Done::Hidden);
}

void run_free_models(Guest *g, const decomp::CallState &in, GuestRegs &out) {
    models_freed(in);
    original(g, kFreeModels, in, out);
}

struct Install {
    Install() {
        state().enabled = !flag("D012_NO_RULESET_MARKS");
        state().trace = flag("D012_TRACE_RULESET_MARKS");
        if (!state().enabled) {
            std::cout << "[ruleset-marks] D012_NO_RULESET_MARKS: no banned marks on the lists" << std::endl;
            return;
        }
        using decomp::Module;
        using decomp::Returns;
        static const decomp::Override ours[] = {
            {kShowList, "ruleset_marks_show_list", Module::Main, Returns::Nothing, &run_show_list},
            {kHideList, "ruleset_marks_hide_list", Module::Main, Returns::Nothing, &run_hide_list},
        };
        decomp::add_overrides(ours, sizeof ours / sizeof ours[0], true);
        // The versus rows' overrides call ours (d012_versus_menu.cpp), when
        // they are there.
        if (versus::enabled() || training::enabled()) return;
        static const decomp::Override shared[] = {
            {kMakeParts, "ruleset_marks_make_parts", Module::Main, Returns::Nothing, &run_make_parts},
            {kDrawList, "ruleset_marks_draw_list", Module::Main, Returns::Nothing, &run_draw_list},
            {kPlaceList, "ruleset_marks_place_list", Module::Main, Returns::Nothing, &run_place_list},
            {kFreeModels, "ruleset_marks_free_models", Module::Main, Returns::Nothing, &run_free_models},
        };
        decomp::add_overrides(shared, sizeof shared / sizeof shared[0], true);
    }
} install;

}  // namespace

void parts_made(Guest *g, const decomp::CallState &in) {
    if (!state().enabled) return;
    const std::uint32_t models = in.gpr[4], parts = in.gpr[5], table = in.gpr[6];
    for (std::size_t i = 0; i < kLists.size(); ++i) {
        const List &list = kLists[i];
        // Every one of these tables starts with part 0, of the icons' model.
        if (table != list.part_table || u16(g, table) != 0u || u16(g, table + 2u) != static_cast<std::uint32_t>(list.model))
            continue;
        const std::uint32_t model = g_ld32(g, models + 4u * static_cast<std::uint32_t>(list.model));
        if (model == 0u) continue;
        Screen &screen = state().screens[i];
        screen = Screen{};
        for (std::uint32_t &mark : screen.marks) mark = g_call1(g, kNewPart, model);
        screen.models = models;
        screen.parts = parts;
        if (state().trace) std::cout << "[ruleset-marks] " << list.name << " opened" << std::endl;
    }
}

void list_drawn(Guest *g, const decomp::CallState &in) { follow(g, in, Done::Drawn); }
void list_placed(Guest *g, const decomp::CallState &in) { follow(g, in, Done::Placed); }

// The marks go with their model.
void models_freed(const decomp::CallState &in) {
    for (std::size_t i = 0; i < kLists.size(); ++i) {
        Screen &screen = state().screens[i];
        if (screen.models == 0u || screen.models != in.gpr[4]) continue;
        screen = Screen{};
        if (state().trace) std::cout << "[ruleset-marks] " << kLists[i].name << " closed" << std::endl;
    }
}

}  // namespace d012::ruleset_marks
