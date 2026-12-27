// The rules of d012_control_binding.hpp, on the tables alone.
// MIT licence; see port/README.md.
#include "d012_control_binding.hpp"

#include <algorithm>
#include <cstddef>

namespace d012::control_binding {

namespace input = portablekit::input;

namespace {

bool holds(const input::Slots &slots, input::Binding key) {
    return std::find(slots.begin(), slots.end(), key) != slots.end();
}

bool empty(const input::Slots &slots) {
    return std::all_of(slots.begin(), slots.end(), [](input::Binding b) { return b == input::kNone; });
}

// A control a fight cannot do without: not an extra button or a combo, which
// may have no key.
bool needs_key(input::Action action) { return input::extra_bit(action) == 0u && input::combo_index(action) < 0; }

} // namespace

Change press_pad(input::PadBindings &seen, input::Action action, input::PadButton button, std::uint32_t extras,
                 std::uint32_t sharing) {
    const input::PadBindings before = seen;
    const input::PadBindResult done = input::assign_pad(seen, action, button, extras, sharing);
    // No trade for the one button of a PSP control: that control would end up
    // where this one was, and nowhere once this one is cleared.
    if (done.change == input::PadChange::Swapped && input::pad_essential(done.other)) {
        const input::PadSlots &theirs = before[static_cast<std::size_t>(done.other)];
        if (theirs[0] == input::PadButton::None || theirs[1] == input::PadButton::None) {
            seen = before;
            return {Outcome::Refused, done.other};
        }
    }
    switch (done.change) {
    case input::PadChange::None: return {};
    case input::PadChange::Removed: return {Outcome::Removed};
    case input::PadChange::Refused: return {Outcome::Refused, done.other};
    case input::PadChange::Added: return {Outcome::Set};
    case input::PadChange::Swapped:
    case input::PadChange::Taken: return {Outcome::Set, done.other};
    }
    return {};
}

Change press_key(input::Bindings &seen, input::Action action, input::Binding key, std::uint32_t sharing) {
    if (key == input::kNone) return {};
    const std::size_t own = static_cast<std::size_t>(action);
    const bool had = holds(seen[own], key);
    input::Bindings after = seen;
    input::assign(after, action, key, sharing);
    Change change{had ? Outcome::Removed : Outcome::Set};
    for (std::size_t i = 0; i < input::kActions; ++i) {
        const auto other = static_cast<input::Action>(i);
        if (i == own || !holds(seen[i], key) || holds(after[i], key)) continue;
        if (empty(after[i]) && needs_key(other)) return {Outcome::Refused, other};
        change.other = other;
    }
    seen = after;
    return change;
}

} // namespace d012::control_binding
