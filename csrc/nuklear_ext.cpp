/* pyNuklear - nanobind bindings.
 *
 * This C++ translation unit binds Nuklear + the GLFW/GL3 backend to Python via
 * nanobind.  It only includes the *declarations* from nuklear.h (NO
 * NK_IMPLEMENTATION here -- that lives in nuklear_impl.c), so the same
 * NK_INCLUDE_* macros are defined below to keep struct layouts identical
 * across the two translation units.
 *
 * Structure:
 *   - the value structs, the ~11 complex functions (pointer out-params, char**,
 *     the str-based edit_string), the nkWrapper_* shims and the GLFW/GL3 backend
 *     are CURATED here by hand;
 *   - the ~220 "simple" functions (every param/return is a scalar, string, bound
 *     struct, ctx*, or enum) are GENERATED from nuklear.h by tools/gen_bindings.py
 *     into nuklear_ext_generated.inc, #included inside NB_MODULE below. Run
 *     `make generate` to refresh it; `make check-generated` asserts it's current.
 *
 * The widget-id hash trick stays in Python: we expose nk_tree_push_hashed (in the
 * generated set) / nk_tree_state_push (below) and the Python layer supplies the
 * caller's filename+line as the hash seed (see callerFrameInfo in nuklear.py).
 */
#include <nanobind/nanobind.h>
#include <nanobind/stl/string.h>
#include <nanobind/stl/vector.h>
#include <nanobind/stl/tuple.h>

#include <cstdint>
#include <cstring>
#include <vector>
#include <string>

#define NK_INCLUDE_FIXED_TYPES
#define NK_INCLUDE_STANDARD_IO
#define NK_INCLUDE_STANDARD_VARARGS
#define NK_INCLUDE_DEFAULT_ALLOCATOR
#define NK_INCLUDE_VERTEX_BUFFER_OUTPUT
#define NK_INCLUDE_FONT_BAKING
#define NK_INCLUDE_DEFAULT_FONT
/* nuklear.h manages its own `extern "C"` guards (and has C++-only template
 * sections at the end), so it must NOT be wrapped in extern "C" here. */
#include "nuklear.h"

namespace nb = nanobind;

/* Nuklear declares constructor *functions* named nk_vec2/nk_rect/... that shadow
 * the like-named struct tags, so the bare names don't work as types in C++.
 * Alias every value-struct tag so both this file and the generated .inc can use
 * plain type names. */
using NkColor  = struct nk_color;
using NkColorf = struct nk_colorf;
using NkVec2   = struct nk_vec2;
using NkVec2i  = struct nk_vec2i;
using NkRect   = struct nk_rect;
using NkRecti  = struct nk_recti;
using NkScroll = struct nk_scroll;

/* ----- backend + wrapper functions, declared (defined in nuklear_impl.c) -----
 * nk_glfw_init_state lives in the backend header (which we don't include here),
 * so nk_glfw3_init is declared taking a plain int -- harmless under C linkage. */
struct GLFWwindow;
extern "C" {
struct nk_context *nk_glfw3_init(GLFWwindow *win, int init_state);
void nk_glfw3_shutdown(void);
void nk_glfw3_font_stash_begin(struct nk_font_atlas **atlas);
void nk_glfw3_font_stash_end(void);
void nk_glfw3_new_frame(void);
void nk_glfw3_render(enum nk_anti_aliasing, int max_vertex_buffer, int max_element_buffer);

int   nkWrapper_context_set_style_window_header_align(struct nk_context *, enum nk_style_header_align);
int   nkWrapper_input_is_mouse_hovering_rect(struct nk_context *, NkRect);
int   nkWrapper_style_push_window_spacing(struct nk_context *, NkVec2);
int   nkWrapper_style_push_button_rounding(struct nk_context *, float);
float nkWrapper_get_text_width(struct nk_context *, char *);
int   nkWrapper_button_label_active(struct nk_context *, char *);
}

/* nk_plugin_filter table, selected by integer id from Python (so we never have
 * to round-trip a C function pointer through Python). */
static nk_plugin_filter filter_table(int id) {
    switch (id) {
        case 0: return nk_filter_default;
        case 1: return nk_filter_ascii;
        case 2: return nk_filter_float;
        case 3: return nk_filter_decimal;
        case 4: return nk_filter_hex;
        case 5: return nk_filter_oct;
        case 6: return nk_filter_binary;
        default: return nk_filter_default;
    }
}

NB_MODULE(_nuklearc, m) {
    m.doc() = "nanobind bindings to Nuklear + the GLFW/OpenGL3 backend";

    /* -------------------------- opaque handles --------------------------- */
    nb::class_<nk_context>(m, "Context");

    /* ----------------------------- structs ------------------------------- */
    nb::class_<NkColor>(m, "Color")
        .def(nb::init<>())
        .def("__init__", [](NkColor *c, int r, int g, int b, int a) {
            c->r = (nk_byte)r; c->g = (nk_byte)g; c->b = (nk_byte)b; c->a = (nk_byte)a;
        }, nb::arg("r"), nb::arg("g"), nb::arg("b"), nb::arg("a"))
        .def_rw("r", &NkColor::r).def_rw("g", &NkColor::g)
        .def_rw("b", &NkColor::b).def_rw("a", &NkColor::a);

    nb::class_<NkColorf>(m, "ColorF")
        .def(nb::init<>())
        .def("__init__", [](NkColorf *c, float r, float g, float b, float a) {
            c->r = r; c->g = g; c->b = b; c->a = a;
        }, nb::arg("r"), nb::arg("g"), nb::arg("b"), nb::arg("a"))
        .def_rw("r", &NkColorf::r).def_rw("g", &NkColorf::g)
        .def_rw("b", &NkColorf::b).def_rw("a", &NkColorf::a);

    nb::class_<NkVec2>(m, "Vec2")
        .def(nb::init<>())
        .def("__init__", [](NkVec2 *v, float x, float y) { v->x = x; v->y = y; },
             nb::arg("x"), nb::arg("y"))
        .def_rw("x", &NkVec2::x).def_rw("y", &NkVec2::y);

    nb::class_<NkVec2i>(m, "Vec2i")
        .def(nb::init<>())
        .def("__init__", [](NkVec2i *v, int x, int y) {
            v->x = (short)x; v->y = (short)y; }, nb::arg("x"), nb::arg("y"))
        .def_rw("x", &NkVec2i::x).def_rw("y", &NkVec2i::y);

    nb::class_<NkRect>(m, "Rect")
        .def(nb::init<>())
        .def("__init__", [](NkRect *r, float x, float y, float w, float h) {
            r->x = x; r->y = y; r->w = w; r->h = h; },
             nb::arg("x"), nb::arg("y"), nb::arg("w"), nb::arg("h"))
        .def_rw("x", &NkRect::x).def_rw("y", &NkRect::y)
        .def_rw("w", &NkRect::w).def_rw("h", &NkRect::h);

    nb::class_<NkRecti>(m, "Recti")
        .def(nb::init<>())
        .def("__init__", [](NkRecti *r, int x, int y, int w, int h) {
            r->x = (short)x; r->y = (short)y; r->w = (short)w; r->h = (short)h; },
             nb::arg("x"), nb::arg("y"), nb::arg("w"), nb::arg("h"))
        .def_rw("x", &NkRecti::x).def_rw("y", &NkRecti::y)
        .def_rw("w", &NkRecti::w).def_rw("h", &NkRecti::h);

    nb::class_<NkScroll>(m, "Scroll")
        .def(nb::init<>())
        .def("__init__", [](NkScroll *s, unsigned x, unsigned y) { s->x = x; s->y = y; },
             nb::arg("x"), nb::arg("y"))
        .def_rw("x", &NkScroll::x).def_rw("y", &NkScroll::y);

    /* ---------------- generated: ~220 simple function bindings ----------- */
#include "nuklear_ext_generated.inc"

    /* ------------------- curated: complex functions ---------------------- */
    /* out-params and other shapes the generator can't express. Names here must
     * match tools/gen_bindings.py OVERRIDES so they are never double-defined. */
    m.def("nk_layout_row", [](nk_context *c, int fmt, float h, std::vector<float> ratio) {
        nk_layout_row(c, (enum nk_layout_format)fmt, h, (int)ratio.size(), ratio.data()); });

    m.def("nk_tree_state_push", [](nk_context *c, int type, const char *title, int state) {
        enum nk_collapse_states st = (enum nk_collapse_states)state;
        int ret = (int)nk_tree_state_push(c, (enum nk_tree_type)type, title, &st);
        return std::make_tuple(ret, (int)st); });

    m.def("nk_checkbox_label", [](nk_context *c, const char *t, int active) {
        int a = active; int changed = (int)nk_checkbox_label(c, t, &a);
        return std::make_tuple(changed, a); });

    m.def("nk_selectable_label", [](nk_context *c, const char *t, unsigned align, int value) {
        int v = value; int changed = (int)nk_selectable_label(c, t, align, &v);
        return std::make_tuple(changed, v); });

    m.def("nk_slider_float", [](nk_context *c, float mn, float val, float mx, float step) {
        float v = val; int changed = (int)nk_slider_float(c, mn, &v, mx, step);
        return std::make_tuple(changed, v); });

    m.def("nk_slider_int", [](nk_context *c, int mn, int val, int mx, int step) {
        int v = val; int changed = (int)nk_slider_int(c, mn, &v, mx, step);
        return std::make_tuple(changed, v); });

    m.def("nk_progress", [](nk_context *c, long cur, long max, int modifyable) {
        nk_size v = (nk_size)cur; int changed = (int)nk_progress(c, &v, (nk_size)max, modifyable);
        return std::make_tuple(changed, (long)v); });

    m.def("nk_property_int", [](nk_context *c, const char *name, int mn, int val, int mx,
                                int step, float inc) {
        int v = val; nk_property_int(c, name, mn, &v, mx, step, inc); return v; });

    m.def("nk_property_float", [](nk_context *c, const char *name, float mn, float val, float mx,
                                  float step, float inc) {
        float v = val; nk_property_float(c, name, mn, &v, mx, step, inc); return v; });

    m.def("nk_edit_string", [](nk_context *c, unsigned flags, std::string text, int max, int filter_id) {
        std::vector<char> buf((size_t)max + 1, 0);
        int len = (int)text.size();
        if (len > max) len = max;
        memcpy(buf.data(), text.data(), (size_t)len);
        nk_flags ev = nk_edit_string(c, flags, buf.data(), &len, max + 1, filter_table(filter_id));
        return std::make_tuple((unsigned)ev, std::string(buf.data(), (size_t)len)); });

    m.def("nk_combo", [](nk_context *c, std::vector<std::string> items, int selected,
                         int item_height, NkVec2 size) {
        std::vector<const char *> ptrs;
        for (auto &s : items) ptrs.push_back(s.c_str());
        return nk_combo(c, ptrs.data(), (int)ptrs.size(), selected, item_height, size); });

    /* nk_labelf is variadic in C; expose a preformatted-string convenience that
     * routes to nk_label (the Python side formats the string). */
    m.def("nk_labelf", [](nk_context *c, unsigned align, const char *t) { nk_label(c, t, align); });

    /* ------------------------- nkWrapper_* shims ------------------------- */
    m.def("nkWrapper_context_set_style_window_header_align", [](nk_context *c, int a) {
        return nkWrapper_context_set_style_window_header_align(c, (enum nk_style_header_align)a); });
    m.def("nkWrapper_input_is_mouse_hovering_rect", &nkWrapper_input_is_mouse_hovering_rect);
    m.def("nkWrapper_style_push_window_spacing", &nkWrapper_style_push_window_spacing);
    m.def("nkWrapper_style_push_button_rounding", &nkWrapper_style_push_button_rounding);
    m.def("nkWrapper_get_text_width", [](nk_context *c, const char *s) {
        return nkWrapper_get_text_width(c, (char *)s); });
    m.def("nkWrapper_button_label_active", [](nk_context *c, const char *s) {
        return nkWrapper_button_label_active(c, (char *)s); });

    /* ----------------------- GLFW/GL3 backend --------------------------- */
    /* The GLFW window arrives from pyglfw as a pointer; the Python layer passes
     * its address as an integer, which we reinterpret here. */
    m.def("nk_glfw3_init", [](uintptr_t win, int init_state) {
        return nk_glfw3_init(reinterpret_cast<GLFWwindow *>(win), init_state); },
        nb::rv_policy::reference);
    m.def("nk_glfw3_shutdown", &nk_glfw3_shutdown);
    /* Default-font convenience: begin+end a font stash with no custom fonts. */
    m.def("nk_glfw3_font_stash_begin", []() {
        struct nk_font_atlas *atlas = nullptr;
        nk_glfw3_font_stash_begin(&atlas); });
    m.def("nk_glfw3_font_stash_end", &nk_glfw3_font_stash_end);
    m.def("nk_glfw3_new_frame", &nk_glfw3_new_frame);
    m.def("nk_glfw3_render", [](int aa, int max_vtx, int max_elem) {
        nk_glfw3_render((enum nk_anti_aliasing)aa, max_vtx, max_elem); });
}
