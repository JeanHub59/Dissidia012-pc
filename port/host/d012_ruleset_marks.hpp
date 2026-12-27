#pragma once

// The ruleset's banned mark on Customize's lists (d012_ruleset_marks.cpp).
// The local versus rows override some of the main functions this follows
// (d012_versus_menu.cpp) and call these from them; without versus or
// Training this file's own overrides do. MIT licence; see port/README.md.

#include "d012_decomp_harness.hpp"

namespace d012::ruleset_marks {

// main 0x088D3B88 (models, parts, table, ...), before the parts are made.
void parts_made(Guest *g, const decomp::CallState &in);
// main 0x088D3CF0 (models, parts, list), after its parts are drawn.
void list_drawn(Guest *g, const decomp::CallState &in);
// main 0x088D3F00 (models, parts, list), after its parts are attached again.
void list_placed(Guest *g, const decomp::CallState &in);
// main 0x088D3A04 (models), before they are freed.
void models_freed(const decomp::CallState &in);

}  // namespace d012::ruleset_marks
