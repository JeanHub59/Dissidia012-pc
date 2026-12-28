// A control's pad button and key from the game's own screens
// (d012_control_binding.hpp): the player's settings.
// MIT licence; see port/README.md.
#include "d012_control_binding.hpp"

#include "d012_button_prompts.hpp"
#include "profile.hpp"
#include "settings/settings.hpp"

#if defined(PORTABLEKIT_HAS_RENDERER)
#include <SDL3/SDL.h>
#endif

#include <cstddef>

namespace d012::control_binding {

namespace input = portablekit::input;
namespace settings = portablekit::settings;

namespace {

// Whether Confirm button has the face buttons the other way round from the
// game's own, which settings.ini's table is kept without.
bool faces_switched(const settings::Settings &s) {
    return s.confirm_south != (portablekit::game().confirm_button == 1u);
}

// The buttons as the player sees and presses them.
input::PadBindings seen_pad(const settings::Settings &s) {
    return input::with_switches(input::played_pad_bindings(s.pad_buttons), faces_switched(s), s.swap_triggers);
}

// As the Gamepad buttons page keeps them: × and ○ traded on the bottom and
// right buttons are Confirm button the other way, and L and R on the triggers
// Swap shoulders and triggers, so the port's own menu follows.
void keep_pad(settings::Settings &s, const input::PadBindings &seen) {
    input::PadBindings kept = input::with_switches(seen, faces_switched(s), s.swap_triggers);
    if (input::face_traded(kept) && settings::overridden_by("input.confirm").empty()) {
        s.confirm_south = !s.confirm_south;
        kept = input::with_switches(kept, true, false);
    }
    if (input::triggers_traded(kept) && settings::overridden_by("input.swap_triggers").empty()) {
        s.swap_triggers = !s.swap_triggers;
        kept = input::with_switches(kept, false, true);
    }
    s.pad_buttons = kept;
    settings::save();
}

} // namespace

std::string pad_names(input::Action action) {
    std::string out;
    const input::PadBindings seen = seen_pad(settings::current());
    for (const input::PadButton button : seen[static_cast<std::size_t>(action)]) {
        if (button == input::PadButton::None) continue;
        if (!out.empty()) out += " / ";
        out += prompt_button_name(current_button_prompts(), button);
    }
    return out;
}

std::string key_names(input::Action action) {
    return input::format(input::played_bindings(settings::current().bindings)[static_cast<std::size_t>(action)]);
}

std::string control_name(input::Action action) {
    std::string name;
    if (const portablekit::ComboControl *combo = portablekit::combo_control(action)) name = combo->label;
    else if (const char *label = portablekit::extra_label(action)) name = label;
    else name = input::info(action).label;
    if (const std::size_t cut = name.find(" ("); cut != std::string::npos) name.erase(cut);
    return name;
}

Change set_pad(input::Action action, input::PadButton button) {
    settings::Settings &s = settings::current();
    input::PadBindings seen = seen_pad(s);
    const Change change =
        press_pad(seen, action, button, portablekit::active_extra_buttons(), portablekit::binding_sharing());
    if (change.outcome == Outcome::Set || change.outcome == Outcome::Removed) keep_pad(s, seen);
    return change;
}

Change set_key(input::Action action, input::Binding key) {
    settings::Settings &s = settings::current();
    input::Bindings seen = input::played_bindings(s.bindings);
    const Change change = press_key(seen, action, key, portablekit::binding_sharing());
    if (change.outcome == Outcome::Set || change.outcome == Outcome::Removed) {
        s.bindings = seen;
        settings::save();
    }
    return change;
}

bool clear_pad(input::Action action) {
    settings::Settings &s = settings::current();
    input::PadSlots &row = s.pad_buttons[static_cast<std::size_t>(action)];
    if (row == input::PadSlots{}) return false;
    row = {};
    settings::save();
    return true;
}

bool clear_key(input::Action action) {
    settings::Settings &s = settings::current();
    input::Slots &row = s.bindings[static_cast<std::size_t>(action)];
    if (row == input::Slots{}) return false;
    row = {};
    settings::save();
    return true;
}

bool pad_held() {
#if defined(PORTABLEKIT_HAS_RENDERER)
    int count = 0;
    const float point = settings::current().trigger;
    SDL_JoystickID *const pads = SDL_GetGamepads(&count);
    bool held = false;
    for (int i = 0; pads != nullptr && i < count && !held; ++i) {
        SDL_Gamepad *const pad = SDL_GetGamepadFromID(pads[i]);
        if (pad == nullptr) continue;
        for (int b = 0; b < SDL_GAMEPAD_BUTTON_COUNT && !held; ++b)
            held = SDL_GetGamepadButton(pad, static_cast<SDL_GamepadButton>(b));
        for (const SDL_GamepadAxis axis : {SDL_GAMEPAD_AXIS_LEFT_TRIGGER, SDL_GAMEPAD_AXIS_RIGHT_TRIGGER})
            held = held || static_cast<float>(SDL_GetGamepadAxis(pad, axis)) / 32767.0f > point;
    }
    SDL_free(pads);
    return held;
#else
    return false;
#endif
}

bool anything_held() {
#if defined(PORTABLEKIT_HAS_RENDERER)
    int count = 0;
    const bool *const keys = SDL_GetKeyboardState(&count);
    for (int i = 0; keys != nullptr && i < count; ++i)
        if (keys[i]) return true;
    if (SDL_GetMouseState(nullptr, nullptr) != 0u) return true;
#endif
    return pad_held();
}

} // namespace d012::control_binding
