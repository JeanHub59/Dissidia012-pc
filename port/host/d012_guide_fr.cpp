#include "d012_guide_fr.hpp"
#include "d012_hud_scale.hpp"
#include "hle/hle_common.hpp"
#include "psprecomp/runtime.hpp"

#if defined(PORTABLEKIT_HAS_RENDERER)
#include "d012_button_prompts.hpp"
#include "imgui.h"
#include "input/bindings.hpp"
#include "settings/settings.hpp"
#include "ui/ui.hpp"
#endif

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

namespace d012::guide_fr {
namespace {

constexpr std::uint32_t kSceCtrlReadBufferPositive = 0x1F803938u;
constexpr std::uint32_t kBattleManager = 0x089D6A10u;
constexpr std::uint32_t kFieldHud = 0x7A4u;
constexpr std::uint32_t kHudGuideHalf = 0xA8Cu + 0x124u + 0x1Cu;
constexpr std::uint32_t kGuideLines = 0x810u;
constexpr std::uint32_t kLineState = 0x0Cu;
constexpr std::uint32_t kLineSprite = 0x10u;
constexpr std::uint32_t kLineMessage = 0x48u;
constexpr std::uint32_t kSpriteX = 0x10u;
constexpr std::uint32_t kSpriteY = 0x14u;
constexpr std::size_t kMaxLines = 16u;

bool ram(std::uint32_t a) { return a >= 0x08800000u && a < 0x0C000000u; }

std::uint32_t rd32(const psprecomp::GuestMemory &mem, std::uint32_t a) {
    if (!ram(a)) return 0u;
    return mem.load32(a);
}

float rdf32(const psprecomp::GuestMemory &mem, std::uint32_t a) {
    const std::uint32_t u = rd32(mem, a);
    float f = 0.0f;
    std::memcpy(&f, &u, 4u);
    return f;
}

enum class Btn { None, Cross, Circle, Square, Triangle, L, R, Exp, Ap, RankS, RankA, RankB, RankC, RankD, RankE };

struct Piece {
    std::string text;
    Btn btn = Btn::None;
};

using LinePieces = std::vector<Piece>;

bool translate_message(std::uint32_t id, std::uint32_t p4c, std::uint32_t p50, std::uint32_t p54, std::uint32_t p58, LinePieces &out) {
    out.clear();
    auto txt = [&](const char *s) { out.push_back(Piece{s, Btn::None}); };
    auto btn = [&](Btn b) { out.push_back(Piece{"", b}); };
    switch (id) {
    case 1:
        txt("Une attaque "); btn(Btn::Square); txt(" peut finir le combat !");
        return true;
    case 7:
        btn(Btn::Cross); txt(" : R\u00e9tablissement a\u00e9rien");
        return true;
    case 8:
        btn(Btn::Cross); txt(" : Poursuite");
        return true;
    case 9:
        btn(Btn::Circle); txt(" ou "); btn(Btn::Square); txt(" : Attaquer");
        return true;
    case 10:
        btn(Btn::Circle); txt(" ou "); btn(Btn::Square); txt(" : Esquiver");
        return true;
    case 12:
        btn(Btn::R); txt(" + "); btn(Btn::Square); txt(" : Activer le mode EX");
        return true;
    case 14:
        txt("Sph\u00e8re EX apparue !");
        return true;
    case 15: {
        char buf[48];
        std::snprintf(buf, sizeof buf, " +%u !", p54);
        btn(Btn::Exp); txt(buf);
        return true;
    }
    case 143:
        btn(Btn::RankS); txt(" Accessoire cr\u00e9\u00e9 !");
        return true;
    case 144:
        btn(Btn::RankA); txt(" Accessoire cr\u00e9\u00e9 !");
        return true;
    case 145:
        btn(Btn::RankB); txt(" Accessoire cr\u00e9\u00e9 !");
        return true;
    case 146:
        btn(Btn::RankC); txt(" Accessoire cr\u00e9\u00e9 !");
        return true;
    case 147:
        btn(Btn::RankD); txt(" Accessoire cr\u00e9\u00e9 !");
        return true;
    case 148:
        btn(Btn::RankE); txt(" Accessoire cr\u00e9\u00e9 !");
        return true;
    case 156:
        btn(Btn::L); txt(" + "); btn(Btn::Circle); txt(" : \u00c9change Soutien");
        return true;
    case 158:
        txt("Jauge de Soutien verrouill\u00e9e !");
        return true;
    case 162:
        btn(Btn::L); txt(" + "); btn(Btn::Circle); txt(" : Appeler le Soutien");
        return true;
    case 193:
        txt("Maintenez "); btn(Btn::L); txt(" et appuyez sur "); btn(Btn::R); txt(" pour changer de r\u00f4le !");
        return true;
    case 194: case 195: case 196: case 197: case 198:
    case 199: case 200: case 201: case 202: case 203: {
        char buf[48];
        std::snprintf(buf, sizeof buf, " +%u !", id - 193u);
        btn(Btn::Ap); txt(buf);
        return true;
    }
    default:
        return false;
    }
}

struct ActiveLine {
    std::uint32_t sprite = 0u;
    std::uint32_t msg_id = 0u;
    std::uint32_t p4c = 0u, p50 = 0u, p54 = 0u, p58 = 0u;
    float x = 12.0f;
    float y = 39.0f;
    bool translated = false;
    std::chrono::steady_clock::time_point drawn_at{};
};

struct Snapshot {
    std::chrono::steady_clock::time_point updated{};
    std::array<ActiveLine, kMaxLines> lines{};
    std::size_t count = 0u;
};

std::mutex &snap_lock() {
    static std::mutex m;
    return m;
}

Snapshot &snap() {
    static Snapshot s;
    return s;
}

void update(const psprecomp::GuestMemory &mem) {
    const std::uint32_t field = rd32(mem, kBattleManager);
    if (!ram(field) || rd32(mem, field + 0x240u) != 0u) { const std::lock_guard<std::mutex> hold(snap_lock()); snap().count = 0u; return; }
    const std::uint32_t hud = rd32(mem, field + kFieldHud);

    Snapshot next{};
    next.updated = std::chrono::steady_clock::now();
    LinePieces tmp;
    const std::lock_guard<std::mutex> hold(snap_lock());
    std::uint32_t line = ram(hud) ? rd32(mem, hud + kHudGuideHalf + kGuideLines) : 0u;
        for (std::size_t n = 0; ram(line) && n < 32u && next.count < kMaxLines; line = rd32(mem, line), ++n) {
        const std::uint32_t state = rd32(mem, line + kLineState);
        if (state == 0u) continue;
        const std::uint32_t sprite = rd32(mem, line + kLineSprite);
        if (!ram(sprite)) continue;
        const float y = rdf32(mem, sprite + kSpriteY);
        if (y < -100.0f || y > 272.0f) continue;
        const float x = rdf32(mem, sprite + kSpriteX);
        const std::uint32_t msg_id = rd32(mem, line + kLineMessage);
        const std::uint32_t p54 = rd32(mem, line + 0x54u);
        std::uint32_t p4c = rd32(mem, line + 0x4Cu);
        const std::uint32_t p50 = rd32(mem, line + 0x50u);
        const std::uint32_t p58 = rd32(mem, line + 0x58u);

        const bool tr = translate_message(msg_id, p4c, p50, p54, p58, tmp);
        std::chrono::steady_clock::time_point prev_drawn{};
        for (std::size_t k = 0; k < snap().count; ++k) {
            if (snap().lines[k].sprite == sprite) {
                prev_drawn = snap().lines[k].drawn_at;
                break;
            }
        }
        next.lines[next.count++] = ActiveLine{sprite, msg_id, p4c, p50, p54, p58, x, y, tr, prev_drawn};
    }
    snap() = next;
}

#if defined(PORTABLEKIT_HAS_RENDERER)
std::string btn_label(Btn b) {
    if (b == Btn::Exp) return "EXP";
    if (b == Btn::Ap) return "PC";
    if (b == Btn::RankS) return "\u2605S";
    if (b == Btn::RankA) return "\u2605A";
    if (b == Btn::RankB) return "\u2605B";
    if (b == Btn::RankC) return "\u2605C";
    if (b == Btn::RankD) return "\u2605D";
    if (b == Btn::RankE) return "\u2605E";
    namespace pki = portablekit::input;
    const pki::ButtonPrompts prompts = current_button_prompts();
    const bool swap = portablekit::settings::current().swap_triggers;
    if (b == Btn::L) {
        switch (prompts.style) {
        case pki::PromptStyle::Xbox: return swap ? "LT" : "LB";
        case pki::PromptStyle::Nintendo: return swap ? "ZL" : "L";
        case pki::PromptStyle::Keyboard: return "A";
        default: return swap ? "L2" : "L1";
        }
    }
    if (b == Btn::R) {
        switch (prompts.style) {
        case pki::PromptStyle::Xbox: return swap ? "RT" : "RB";
        case pki::PromptStyle::Nintendo: return swap ? "ZR" : "R";
        case pki::PromptStyle::Keyboard: return "E";
        default: return swap ? "R2" : "R1";
        }
    }
    const pki::FaceButton which =
        b == Btn::Cross ? prompts.cross :
        b == Btn::Circle ? prompts.circle :
        b == Btn::Square ? prompts.square : prompts.triangle;
    const auto face = [&](const char *south, const char *east, const char *west, const char *north) {
        switch (which) {
        case pki::FaceButton::South: return std::string(south);
        case pki::FaceButton::East: return std::string(east);
        case pki::FaceButton::West: return std::string(west);
        case pki::FaceButton::North: return std::string(north);
        }
        return std::string(south);
    };
    switch (prompts.style) {
    case pki::PromptStyle::Xbox: return face("A", "B", "X", "Y");
    case pki::PromptStyle::Nintendo: return face("B", "A", "Y", "X");
    default: return std::string();
    }
}

bool overlay_visible() {
    const std::lock_guard<std::mutex> hold(snap_lock());
    if (snap().count == 0u) return false;
    return std::chrono::steady_clock::now() - snap().updated < std::chrono::milliseconds(150);
}

void overlay_draw() {
    Snapshot cur{};
    {
        const std::lock_guard<std::mutex> hold(snap_lock());
        cur = snap();
    }
    if (cur.count == 0u) return;
    const portablekit::ui::GamePicture picture = portablekit::ui::game_picture();
    const float hs = d012::hud_scale::drawn_scale();
    const float sx = (picture.width / 480.0f) * hs;
    const float sy = (picture.height / 272.0f) * hs;
    ImDrawList *draw = ImGui::GetForegroundDrawList();
    ImFont *font = portablekit::ui::game_text_font();
    const float size = 9.8f * sy;
    const float outline = std::max(1.0f, 0.8f * sy);
    constexpr ImU32 kWhite = IM_COL32(255, 255, 255, 255);

    LinePieces pieces;
    for (std::size_t i = 0; i < cur.count; ++i) {
        const ActiveLine &al = cur.lines[i];
        if (al.translated && std::chrono::steady_clock::now() - al.drawn_at > std::chrono::milliseconds(120)) continue;
        const float middle = al.y - 8.5f;
        const float top = picture.top + middle * sy - size * 0.5f;
        if (!al.translated) {
            static const bool show_ids = [] {
                const char *v = std::getenv("D012_GUIDE_IDS");
                return v != nullptr && *v != '\0' && std::strcmp(v, "0") != 0;
            }();
            if (show_ids) {
                char tag[96];
                std::snprintf(tag, sizeof tag, "[ID=%u | %u]", al.msg_id, al.p54);
                const ImVec2 t(picture.left + 260.0f * sx, top);
                draw->AddText(font, size * 0.85f, t, IM_COL32(255, 230, 80, 255), tag);
            }
            continue;
        }
        translate_message(al.msg_id, al.p4c, al.p50, al.p54, al.p58, pieces);
        float x = picture.left + 12.0f * sx;
        for (const Piece &p : pieces) {
            if (p.btn != Btn::None) {
                const std::string lbl = btn_label(p.btn);
                const float h = size * 0.95f;
                const float tw = lbl.empty() ? 0.0f : font->CalcTextSizeA(size * 0.8f, 1.0e9f, 0.0f, lbl.c_str()).x;
                const float w = std::max(h, tw + size * 0.45f);
                const ImVec2 a(x, top + (size - h) * 0.5f), b(x + w, top + (size + h) * 0.5f);
                ImU32 bg = IM_COL32(70, 72, 90, 235);
                if (p.btn == Btn::Exp) bg = IM_COL32(30, 110, 200, 240);
                else if (p.btn == Btn::Ap) bg = IM_COL32(35, 155, 95, 240);
                else if (p.btn == Btn::RankS) bg = IM_COL32(195, 145, 25, 240);
                else if (p.btn == Btn::RankA) bg = IM_COL32(185, 50, 50, 240);
                else if (p.btn == Btn::RankB) bg = IM_COL32(175, 135, 30, 240);
                else if (p.btn == Btn::RankC) bg = IM_COL32(45, 145, 75, 240);
                else if (p.btn == Btn::RankD) bg = IM_COL32(55, 105, 185, 240);
                draw->AddRectFilled(a, b, bg, h * 0.22f);
                draw->AddRect(a, b, IM_COL32(220, 222, 235, 255), h * 0.22f, 0, std::max(1.0f, 0.35f * sy));
                const ImVec2 mid((a.x + b.x) * 0.5f, (a.y + b.y) * 0.5f);
                if (lbl.empty()) {
                    const float r = h * 0.26f;
                    const float st = std::max(1.5f, 0.6f * sy);
                    if (p.btn == Btn::Square) {
                        draw->AddRect(ImVec2(mid.x - r, mid.y - r), ImVec2(mid.x + r, mid.y + r), IM_COL32(255, 140, 215, 255), 0.0f, 0, st);
                    } else if (p.btn == Btn::Circle) {
                        draw->AddCircle(mid, r, IM_COL32(255, 120, 130, 255), 24, st);
                    } else if (p.btn == Btn::Cross) {
                        draw->AddLine(ImVec2(mid.x - r, mid.y - r), ImVec2(mid.x + r, mid.y + r), IM_COL32(130, 180, 255, 255), st);
                        draw->AddLine(ImVec2(mid.x + r, mid.y - r), ImVec2(mid.x - r, mid.y + r), IM_COL32(130, 180, 255, 255), st);
} else if (p.btn == Btn::Triangle) {
draw->AddTriangle(ImVec2(mid.x, mid.y - r), ImVec2(mid.x - r, mid.y + r), ImVec2(mid.x + r, mid.y + r), IM_COL32(110, 235, 175, 255), st);
}
} else {
draw->AddText(font, size * 0.8f, ImVec2(x + (w - tw) * 0.5f, top + size * 0.1f), kWhite, lbl.c_str());
}
x += w;
continue;
}
const ImVec2 t(x, top);
for (const float ring : {0.5f, 1.0f})
for (int dx = -1; dx <= 1; ++dx)
for (int dy = -1; dy <= 1; ++dy)
if (dx != 0 || dy != 0)
draw->AddText(font, size, ImVec2(t.x + dx * outline * ring, t.y + dy * outline * ring),
IM_COL32(40, 40, 48, 255), p.text.c_str());
draw->AddText(font, size, t, kWhite, p.text.c_str());
draw->AddText(font, size, ImVec2(t.x + 0.3f * sx, t.y), kWhite, p.text.c_str());
x += font->CalcTextSizeA(size, 1.0e9f, 0.0f, p.text.c_str()).x;
}
}
}
#endif
} // namespace
bool hide_sprite_text(std::uint32_t sprite) {
if (sprite == 0u) return false;
const std::lock_guard<std::mutex> hold(snap_lock());
for (std::size_t i = 0; i < snap().count; ++i) {
if (snap().lines[i].sprite == sprite && snap().lines[i].translated) {
snap().lines[i].drawn_at = std::chrono::steady_clock::now();
return true;
}
}
return false;
}
void install(portablekit::HleRegistrar &hle) {
static bool installed = false;
if (installed) return;
installed = true;
const portablekit::HleFunction previous = hle.bound_function("sceCtrl", kSceCtrlReadBufferPositive);
if (!previous) return;
hle.bind("sceCtrl", kSceCtrlReadBufferPositive, [previous](psprecomp::Runtime &rt, psprecomp::AllegrexContext &ctx) {
previous(rt, ctx);
update(rt.memory());
});
#if defined(PORTABLEKIT_HAS_RENDERER)
portablekit::ui::add_game_overlay(&overlay_visible, &overlay_draw);
#endif
}
} // namespace d012::guide_fr


