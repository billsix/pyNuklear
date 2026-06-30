/* pyNuklear - nanobind bindings.
 *
 * This C++ translation unit binds Nuklear + the GLFW/GL3 backend to Python via
 * nanobind.  It only includes the *declarations* from nuklear.h (NO
 * NK_IMPLEMENTATION here -- that lives in nuklear_impl.c), so the same
 * NK_INCLUDE_* macros are defined below to keep struct layouts identical
 * across the two translation units.
 *
 * Design notes:
 *   - Structs are bound as nb::class_ (Color, ColorF, Vec2, Vec2i, Rect, Recti,
 *     Image, Scroll).  nk_context is registered as an opaque type so pointers
 *     round-trip.
 *   - Functions that take a real `enum nk_*` parameter are wrapped in small
 *     lambdas taking `int`, so the Python layer can keep passing `SomeEnum.value`
 *     exactly as it did under the old ctypes bindings.
 *   - Functions with C out-parameters (pointers to int/float/nk_size) are
 *     wrapped to return the new value (or a (changed, value) tuple), matching
 *     the semantics the old Python wrappers exposed.
 *   - The widget-id hash trick stays in Python: we expose nk_tree_push_hashed /
 *     nk_tree_state_push and the Python layer supplies the caller's
 *     filename+line as the hash seed (see callerFrameInfo in nuklear.py).
 */
#include <nanobind/nanobind.h>
#include <nanobind/stl/string.h>
#include <nanobind/stl/vector.h>
#include <nanobind/stl/tuple.h>

#include <cstdint>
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

/* Nuklear declares constructor *functions* named nk_vec2/nk_rect/... that
 * shadow the like-named struct tags, so the bare names don't work as types in
 * C++. Alias the tags so we can use plain type names below. */
using NkVec2  = struct nk_vec2;
using NkVec2i = struct nk_vec2i;
using NkRect  = struct nk_rect;
using NkRecti = struct nk_recti;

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
    nb::class_<nk_color>(m, "Color")
        .def(nb::init<>())
        .def("__init__", [](nk_color *c, int r, int g, int b, int a) {
            c->r = (nk_byte)r; c->g = (nk_byte)g; c->b = (nk_byte)b; c->a = (nk_byte)a;
        }, nb::arg("r"), nb::arg("g"), nb::arg("b"), nb::arg("a"))
        .def_rw("r", &nk_color::r).def_rw("g", &nk_color::g)
        .def_rw("b", &nk_color::b).def_rw("a", &nk_color::a);

    nb::class_<nk_colorf>(m, "ColorF")
        .def(nb::init<>())
        .def("__init__", [](nk_colorf *c, float r, float g, float b, float a) {
            c->r = r; c->g = g; c->b = b; c->a = a;
        }, nb::arg("r"), nb::arg("g"), nb::arg("b"), nb::arg("a"))
        .def_rw("r", &nk_colorf::r).def_rw("g", &nk_colorf::g)
        .def_rw("b", &nk_colorf::b).def_rw("a", &nk_colorf::a);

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

    nb::class_<nk_scroll>(m, "Scroll")
        .def(nb::init<>())
        .def("__init__", [](nk_scroll *s, unsigned x, unsigned y) { s->x = x; s->y = y; },
             nb::arg("x"), nb::arg("y"))
        .def_rw("x", &nk_scroll::x).def_rw("y", &nk_scroll::y);

    /* ============================ functions ============================== */
    /* Context */
    m.def("nk_clear", &nk_clear);

    /* Window */
    m.def("nk_begin", [](nk_context *c, const char *t, NkRect b, unsigned f) {
        return (int)nk_begin(c, t, b, f); });
    m.def("nk_begin_titled", [](nk_context *c, const char *n, const char *t, NkRect b, unsigned f) {
        return (int)nk_begin_titled(c, n, t, b, f); });
    m.def("nk_end", &nk_end);
    m.def("nk_window_get_bounds", &nk_window_get_bounds);
    m.def("nk_window_get_position", &nk_window_get_position);
    m.def("nk_window_get_size", &nk_window_get_size);
    m.def("nk_window_get_width", &nk_window_get_width);
    m.def("nk_window_get_height", &nk_window_get_height);
    m.def("nk_window_get_content_region", &nk_window_get_content_region);
    m.def("nk_window_get_content_region_min", &nk_window_get_content_region_min);
    m.def("nk_window_get_content_region_max", &nk_window_get_content_region_max);
    m.def("nk_window_has_focus", [](nk_context *c) { return (int)nk_window_has_focus(c); });
    m.def("nk_window_is_collapsed", [](nk_context *c, const char *n) { return (int)nk_window_is_collapsed(c, n); });
    m.def("nk_window_is_closed", [](nk_context *c, const char *n) { return (int)nk_window_is_closed(c, n); });
    m.def("nk_window_is_hidden", [](nk_context *c, const char *n) { return (int)nk_window_is_hidden(c, n); });
    m.def("nk_window_is_active", [](nk_context *c, const char *n) { return (int)nk_window_is_active(c, n); });
    m.def("nk_window_is_hovered", [](nk_context *c) { return (int)nk_window_is_hovered(c); });
    m.def("nk_window_is_any_hovered", [](nk_context *c) { return (int)nk_window_is_any_hovered(c); });
    m.def("nk_item_is_any_active", [](nk_context *c) { return (int)nk_item_is_any_active(c); });
    m.def("nk_window_set_bounds", &nk_window_set_bounds);
    m.def("nk_window_set_position", &nk_window_set_position);
    m.def("nk_window_set_size", &nk_window_set_size);
    m.def("nk_window_set_focus", &nk_window_set_focus);
    m.def("nk_window_close", &nk_window_close);
    m.def("nk_window_collapse", [](nk_context *c, const char *n, int s) {
        nk_window_collapse(c, n, (enum nk_collapse_states)s); });
    m.def("nk_window_collapse_if", [](nk_context *c, const char *n, int s, int cond) {
        nk_window_collapse_if(c, n, (enum nk_collapse_states)s, cond); });
    m.def("nk_window_show", [](nk_context *c, const char *n, int s) {
        nk_window_show(c, n, (enum nk_show_states)s); });
    m.def("nk_window_show_if", [](nk_context *c, const char *n, int s, int cond) {
        nk_window_show_if(c, n, (enum nk_show_states)s, cond); });

    /* Layout */
    m.def("nk_layout_set_min_row_height", &nk_layout_set_min_row_height);
    m.def("nk_layout_reset_min_row_height", &nk_layout_reset_min_row_height);
    m.def("nk_layout_widget_bounds", &nk_layout_widget_bounds);
    m.def("nk_layout_ratio_from_pixel", &nk_layout_ratio_from_pixel);
    m.def("nk_layout_row_dynamic", &nk_layout_row_dynamic);
    m.def("nk_layout_row_static", &nk_layout_row_static);
    m.def("nk_layout_row_begin", [](nk_context *c, int fmt, float h, int cols) {
        nk_layout_row_begin(c, (enum nk_layout_format)fmt, h, cols); });
    m.def("nk_layout_row_push", &nk_layout_row_push);
    m.def("nk_layout_row_end", &nk_layout_row_end);
    m.def("nk_layout_row", [](nk_context *c, int fmt, float h, std::vector<float> ratio) {
        nk_layout_row(c, (enum nk_layout_format)fmt, h, (int)ratio.size(), ratio.data()); });
    m.def("nk_layout_row_template_begin", &nk_layout_row_template_begin);
    m.def("nk_layout_row_template_push_dynamic", &nk_layout_row_template_push_dynamic);
    m.def("nk_layout_row_template_push_variable", &nk_layout_row_template_push_variable);
    m.def("nk_layout_row_template_push_static", &nk_layout_row_template_push_static);
    m.def("nk_layout_row_template_end", &nk_layout_row_template_end);
    m.def("nk_layout_space_begin", [](nk_context *c, int fmt, float h, int n) {
        nk_layout_space_begin(c, (enum nk_layout_format)fmt, h, n); });
    m.def("nk_layout_space_push", &nk_layout_space_push);
    m.def("nk_layout_space_end", &nk_layout_space_end);
    m.def("nk_layout_space_bounds", &nk_layout_space_bounds);
    m.def("nk_layout_space_to_screen", &nk_layout_space_to_screen);
    m.def("nk_layout_space_to_local", &nk_layout_space_to_local);
    m.def("nk_layout_space_rect_to_screen", &nk_layout_space_rect_to_screen);
    m.def("nk_layout_space_rect_to_local", &nk_layout_space_rect_to_local);

    /* Group */
    m.def("nk_group_begin", [](nk_context *c, const char *t, unsigned f) {
        return (int)nk_group_begin(c, t, f); });
    m.def("nk_group_end", &nk_group_end);

    /* Tree -- the widget-id hash is supplied by the Python caller */
    m.def("nk_tree_push_hashed", [](nk_context *c, int type, const char *title, int state,
                                    const char *hash, int len, int seed) {
        return (int)nk_tree_push_hashed(c, (enum nk_tree_type)type, title,
                                        (enum nk_collapse_states)state, hash, len, seed); });
    m.def("nk_tree_pop", &nk_tree_pop);
    m.def("nk_tree_state_push", [](nk_context *c, int type, const char *title, int state) {
        enum nk_collapse_states st = (enum nk_collapse_states)state;
        int ret = (int)nk_tree_state_push(c, (enum nk_tree_type)type, title, &st);
        return std::make_tuple(ret, (int)st); });

    /* Menu */
    m.def("nk_menubar_begin", &nk_menubar_begin);
    m.def("nk_menubar_end", &nk_menubar_end);
    m.def("nk_menu_begin_label", [](nk_context *c, const char *t, unsigned align, NkVec2 size) {
        return (int)nk_menu_begin_label(c, t, align, size); });
    m.def("nk_menu_item_label", [](nk_context *c, const char *t, unsigned align) {
        return (int)nk_menu_item_label(c, t, align); });
    m.def("nk_menu_end", &nk_menu_end);

    /* Labels / text */
    m.def("nk_label", [](nk_context *c, const char *t, unsigned align) { nk_label(c, t, align); });
    m.def("nk_label_colored", [](nk_context *c, const char *t, unsigned align, nk_color col) {
        nk_label_colored(c, t, align, col); });
    m.def("nk_label_wrap", &nk_label_wrap);
    /* nk_labelf is variadic in C; expose a preformatted-string convenience that
     * routes to nk_label (the Python side formats the string). */
    m.def("nk_labelf", [](nk_context *c, unsigned align, const char *t) { nk_label(c, t, align); });
    m.def("nk_text", [](nk_context *c, const char *t, int len, unsigned align) {
        nk_text(c, t, len, align); });

    /* Buttons */
    m.def("nk_button_label", [](nk_context *c, const char *t) { return (int)nk_button_label(c, t); });
    m.def("nk_button_color", [](nk_context *c, nk_color col) { return (int)nk_button_color(c, col); });
    m.def("nk_button_symbol", [](nk_context *c, int sym) {
        return (int)nk_button_symbol(c, (enum nk_symbol_type)sym); });
    m.def("nk_button_symbol_label", [](nk_context *c, int sym, const char *t, unsigned align) {
        return (int)nk_button_symbol_label(c, (enum nk_symbol_type)sym, t, align); });
    m.def("nk_button_set_behavior", [](nk_context *c, int b) {
        nk_button_set_behavior(c, (enum nk_button_behavior)b); });

    /* Checkbox / option / selectable (out-params) */
    m.def("nk_checkbox_label", [](nk_context *c, const char *t, int active) {
        int a = active; int changed = (int)nk_checkbox_label(c, t, &a);
        return std::make_tuple(changed, a); });
    m.def("nk_option_label", [](nk_context *c, const char *t, int active) {
        return (int)nk_option_label(c, t, active); });
    m.def("nk_selectable_label", [](nk_context *c, const char *t, unsigned align, int value) {
        int v = value; int changed = (int)nk_selectable_label(c, t, align, &v);
        return std::make_tuple(changed, v); });

    /* Sliders / progress / properties (out-params) */
    m.def("nk_slider_float", [](nk_context *c, float mn, float val, float mx, float step) {
        float v = val; int changed = (int)nk_slider_float(c, mn, &v, mx, step);
        return std::make_tuple(changed, v); });
    m.def("nk_slider_int", [](nk_context *c, int mn, int val, int mx, int step) {
        int v = val; int changed = (int)nk_slider_int(c, mn, &v, mx, step);
        return std::make_tuple(changed, v); });
    m.def("nk_slide_int", &nk_slide_int);
    m.def("nk_progress", [](nk_context *c, long cur, long max, int modifyable) {
        nk_size v = (nk_size)cur; int changed = (int)nk_progress(c, &v, (nk_size)max, modifyable);
        return std::make_tuple(changed, (long)v); });
    m.def("nk_property_int", [](nk_context *c, const char *name, int mn, int val, int mx,
                                int step, float inc) {
        int v = val; nk_property_int(c, name, mn, &v, mx, step, inc); return v; });
    m.def("nk_property_float", [](nk_context *c, const char *name, float mn, float val, float mx,
                                  float step, float inc) {
        float v = val; nk_property_float(c, name, mn, &v, mx, step, inc); return v; });
    m.def("nk_propertyi", &nk_propertyi);
    m.def("nk_propertyf", &nk_propertyf);

    /* Edit -- takes a Python string + filter id, returns (event_flags, new_text). */
    m.def("nk_edit_string", [](nk_context *c, unsigned flags, std::string text, int max, int filter_id) {
        std::vector<char> buf((size_t)max + 1, 0);
        int len = (int)text.size();
        if (len > max) len = max;
        memcpy(buf.data(), text.data(), (size_t)len);
        nk_flags ev = nk_edit_string(c, flags, buf.data(), &len, max + 1, filter_table(filter_id));
        return std::make_tuple((unsigned)ev, std::string(buf.data(), (size_t)len)); });

    /* Combo */
    m.def("nk_combo", [](nk_context *c, std::vector<std::string> items, int selected,
                         int item_height, NkVec2 size) {
        std::vector<const char *> ptrs;
        for (auto &s : items) ptrs.push_back(s.c_str());
        return nk_combo(c, ptrs.data(), (int)ptrs.size(), selected, item_height, size); });
    m.def("nk_combo_begin_color", [](nk_context *c, nk_color col, NkVec2 size) {
        return (int)nk_combo_begin_color(c, col, size); });
    m.def("nk_combo_end", &nk_combo_end);

    /* Contextual */
    m.def("nk_contextual_begin", [](nk_context *c, unsigned flags, NkVec2 size, NkRect trigger) {
        return (int)nk_contextual_begin(c, flags, size, trigger); });
    m.def("nk_contextual_item_label", [](nk_context *c, const char *t, unsigned align) {
        return (int)nk_contextual_item_label(c, t, align); });
    m.def("nk_contextual_end", &nk_contextual_end);

    /* Tooltip / popup */
    m.def("nk_tooltip", &nk_tooltip);
    m.def("nk_popup_begin", [](nk_context *c, int type, const char *title, unsigned flags, NkRect b) {
        return (int)nk_popup_begin(c, (enum nk_popup_type)type, title, flags, b); });
    m.def("nk_popup_end", &nk_popup_end);

    /* Chart */
    m.def("nk_chart_begin", [](nk_context *c, int type, int num, float mn, float mx) {
        return (int)nk_chart_begin(c, (enum nk_chart_type)type, num, mn, mx); });
    m.def("nk_chart_add_slot", [](nk_context *c, int type, int count, float mn, float mx) {
        nk_chart_add_slot(c, (enum nk_chart_type)type, count, mn, mx); });
    m.def("nk_chart_push", [](nk_context *c, float v) { return (unsigned)nk_chart_push(c, v); });
    m.def("nk_chart_push_slot", [](nk_context *c, float v, int slot) {
        return (unsigned)nk_chart_push_slot(c, v, slot); });
    m.def("nk_chart_end", &nk_chart_end);

    /* Color picker */
    m.def("nk_color_picker", [](nk_context *c, nk_colorf col, int fmt) {
        return nk_color_picker(c, col, (enum nk_color_format)fmt); });
    m.def("nk_rgb_cf", &nk_rgb_cf);

    /* Widget bounds */
    m.def("nk_widget_bounds", &nk_widget_bounds);
    m.def("nk_widget_width", &nk_widget_width);
    m.def("nk_widget_height", &nk_widget_height);

    /* Input */
    m.def("nk_input_begin", &nk_input_begin);
    m.def("nk_input_end", &nk_input_end);
    m.def("nk_input_motion", &nk_input_motion);
    m.def("nk_input_key", [](nk_context *c, int key, int down) {
        nk_input_key(c, (enum nk_keys)key, down); });
    m.def("nk_input_button", [](nk_context *c, int btn, int x, int y, int down) {
        nk_input_button(c, (enum nk_buttons)btn, x, y, down); });
    m.def("nk_input_scroll", &nk_input_scroll);
    m.def("nk_input_char", [](nk_context *c, int ch) { nk_input_char(c, (char)ch); });

    /* Style stack pops */
    m.def("nk_style_pop_color", [](nk_context *c) { return (int)nk_style_pop_color(c); });
    m.def("nk_style_pop_flags", [](nk_context *c) { return (int)nk_style_pop_flags(c); });
    m.def("nk_style_pop_float", [](nk_context *c) { return (int)nk_style_pop_float(c); });
    m.def("nk_style_pop_font", [](nk_context *c) { return (int)nk_style_pop_font(c); });
    m.def("nk_style_pop_vec2", [](nk_context *c) { return (int)nk_style_pop_vec2(c); });
    m.def("nk_style_pop_style_item", [](nk_context *c) { return (int)nk_style_pop_style_item(c); });

    /* nkWrapper_* shims */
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
