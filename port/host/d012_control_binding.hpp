// A control's pad button and key, shown and changed from one of the game's
// own screens (Training's pause: Reset combo button and Reset combo key)
// instead of PortableKit's Controls pages. Both change the same settings
// (settings.ini's input.pad.* and input.bind.*) by the same rules.
// MIT licence; see port/README.md.
#pragma once

#include "input/bindings.hpp"
#include "input/pad_bindings.hpp"
#include "input/played_bindings.hpp"

#include <cstdint>
#include <string>

namespace d012::control_binding {

// What a press did to the control's row.
enum class Outcome : std::uint8_t {
    None,     // nothing changed (cancelled, or its only pad button again)
    Set,      // the control has it now
    Removed,  // it had it already and no longer does
    Refused,  // it is all another of the PSP's controls has: left there
};
struct Change {
    Outcome outcome = Outcome::None;
    // The control the button or key came from, or that keeps it (Refused);
    // Count for none.
    portablekit::input::Action other = portablekit::input::Action::Count;
};

// The rules, on tables as the player sees them, apart from the settings so
// that d012_tests can check them. `extras` are the extra buttons with rows,
// `sharing` which controls may share a button or key
// (portablekit::binding_sharing()). Unlike the Gamepad buttons page, the only
// button of one of the PSP's controls is refused, never traded.
[[nodiscard]] Change press_pad(portablekit::input::PadBindings &seen, portablekit::input::Action action,
                               portablekit::input::PadButton button, std::uint32_t extras, std::uint32_t sharing);
// Unlike the Keys and mouse buttons page, which shows every control and says
// which needs a key, a key that is the only one of a PSP control or of a
// stick's direction is refused.
[[nodiscard]] Change press_key(portablekit::input::Bindings &seen, portablekit::input::Action action,
                               portablekit::input::Binding key, std::uint32_t sharing);

// The control's buttons as the pad in use prints them, and its keys: "L3",
// "F5 / Mouse Back"; empty for none.
[[nodiscard]] std::string pad_names(portablekit::input::Action action);
[[nodiscard]] std::string key_names(portablekit::input::Action action);
// A control's name on the Controls pages without what follows in brackets.
[[nodiscard]] std::string control_name(portablekit::input::Action action);

// The press taken into the player's settings, which are saved.
Change set_pad(portablekit::input::Action action, portablekit::input::PadButton button);
Change set_key(portablekit::input::Action action, portablekit::input::Binding key);
// The control on no pad button, or on no key; whether it had one.
bool clear_pad(portablekit::input::Action action);
bool clear_key(portablekit::input::Action action);

// Whether any button or trigger is down on any gamepad.
[[nodiscard]] bool pad_held();
// The same, or any key or mouse button.
[[nodiscard]] bool anything_held();

} // namespace d012::control_binding
