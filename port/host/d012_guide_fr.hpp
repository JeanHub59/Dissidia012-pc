#pragma once
#include <cstdint>

namespace portablekit {
class HleRegistrar;
}

namespace d012::guide_fr {
void install(portablekit::HleRegistrar &hle);
bool hide_sprite_text(std::uint32_t sprite);
} // namespace d012::guide_fr
