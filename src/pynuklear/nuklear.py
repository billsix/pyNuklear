# Copyright (c) 2017-2018 William Emerison Six
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# This is the Python surface of pyNuklear.  As of the nanobind migration the
# native code lives in the compiled extension `pynuklear._nuklearc` (built from
# csrc/ by CMake/scikit-build-core).  This module keeps the historical Python
# API stable: the same enums, the `NuklearContext` method layout, and the
# source-location widget-id trick (see callerFrameInfo).  It no longer uses
# ctypes -- it simply calls the nanobind-bound functions in `_nuklearc`.

import inspect
from enum import IntEnum

from pynuklear import _nuklearc as _nk

# Re-export the native struct types so callers keep writing `nk.Rect(...)` etc.
Color = _nk.Color
ColorF = _nk.ColorF
Vec2 = _nk.Vec2
Vec2i = _nk.Vec2i
Rect = _nk.Rect
Recti = _nk.Recti
Scroll = _nk.Scroll
Context = _nk.Context


# nuklear needs to uniquely identify widgets, and one way to do so is to inspect
# the function caller's frame info such as filename and line number.
#
# since callerFrameInfo is a procedure called from a method called from a
# wrapper procedure, we need the frame info from the caller which is three back.
def callerFrameInfo():
    previous_frame = inspect.currentframe().f_back.f_back.f_back
    return inspect.getframeinfo(previous_frame)


# ---------------------------------------------------------------------------
# Enums (pure Python, unchanged from the historical API)
# ---------------------------------------------------------------------------
class Heading(IntEnum):
    UP = 0
    RIGHT = 1
    DOWN = 2
    LEFT = 3


class ButtonBehavior(IntEnum):
    BUTTON_DEFAULT = 0
    BUTTON_REPEATER = 1


class Modify(IntEnum):
    FIXED = 0
    MODIFIABLE = 1


class Orientation(IntEnum):
    VERTICAL = 0
    HORIZONTAL = 1


class CollapseStates(IntEnum):
    MINIMIZED = 0
    MAXIMIZED = 1


class ShowStates(IntEnum):
    HIDDEN = 0
    SHOWN = 1


class ChartType(IntEnum):
    CHART_LINES = 0
    CHART_COLUMN = 1
    CHART_MAX = 2


class ChartEvent(IntEnum):
    CHART_HOVERING = 1
    CHART_CLICKED = 2


class ColorFormat(IntEnum):
    RGB = 0
    RGBA = 1


class PopupType(IntEnum):
    POPUP_STATIC = 0
    POPUP_DYNAMIC = 1


class LayoutFormat(IntEnum):
    DYNAMIC = 0
    STATIC = 1


class TreeType(IntEnum):
    TREE_NODE = 0
    TREE_TAB = 1


class SymbolType(IntEnum):
    SYMBOL_NONE = 0
    SYMBOL_X = 1
    SYMBOL_UNDERSCORE = 2
    SYMBOL_CIRCLE_SOLID = 3
    SYMBOL_CIRCLE_OUTLINE = 4
    SYMBOL_RECT_SOLID = 5
    SYMBOL_RECT_OUTLINE = 6
    SYMBOL_TRIANGLE_UP = 7
    SYMBOL_TRIANGLE_DOWN = 8
    SYMBOL_TRIANGLE_LEFT = 9
    SYMBOL_TRIANGLE_RIGHT = 10
    SYMBOL_PLUS = 11
    SYMBOL_MINUS = 12
    SYMBOL_MAX = 13


class Keys(IntEnum):
    NONE = 0
    SHIFT = 1
    CTRL = 2
    DEL = 3
    ENTER = 4
    TAB = 5
    BACKSPACE = 6
    COPY = 7
    CUT = 8
    PASTE = 9
    UP = 10
    DOWN = 11
    LEFT = 12
    RIGHT = 13
    TEXT_INSERT_MODE = 14
    TEXT_REPLACE_MODE = 15
    TEXT_RESET_MODE = 16
    TEXT_LINE_START = 17
    TEXT_LINE_END = 18
    TEXT_START = 19
    TEXT_END = 20
    TEXT_UNDO = 21
    TEXT_REDO = 22
    TEXT_SELECT_ALL = 23
    TEXT_WORD_LEFT = 24
    TEXT_WORD_RIGHT = 25
    SCROLL_START = 26
    SCROLL_END = 27
    SCROLL_DOWN = 28
    SCROLL_UP = 29
    MAX = 30


class Buttons(IntEnum):
    LEFT = 0
    MIDDLE = 1
    RIGHT = 2
    DOUBLE = 3
    MAX = 4


class AntiAliasing(IntEnum):
    OFF = 0
    ON = 1


class ConvertResult(IntEnum):
    SUCCESS = 0
    INVALID_PARAM = 1
    COMMAND_BUFFER_FULL = 1 << 0
    VERTEX_BUFFER_FULL = 1 << 1
    ELEMENT_BUFFER_FULL = 1 << 2


class PanelFlags(IntEnum):
    WINDOW_BORDER = 1 << 0
    WINDOW_MOVABLE = 1 << 1
    WINDOW_SCALABLE = 1 << 2
    WINDOW_CLOSABLE = 1 << 3
    WINDOW_MINIMIZABLE = 1 << 4
    WINDOW_NO_SCROLLBAR = 1 << 5
    WINDOW_TITLE = 1 << 6
    WINDOW_SCROLL_AUTO_HIDE = 1 << 7
    WINDOW_BACKGROUND = 1 << 8
    WINDOW_SCALE_LEFT = 1 << 9
    WINDOW_NO_INPUT = 1 << 10


class WidgetLayoutStates(IntEnum):
    INVALID = 0
    VALID = 1
    ROM = 2


class WidgetStates(IntEnum):
    MODIFIED = 1 << 0
    INACTIVE = 1 << 1
    ENTERED = 1 << 2
    HOVER = 1 << 3
    ACTIVED = 1 << 4
    LEFT = 1 << 5
    HOVERED = HOVER | MODIFIED
    ACTIVE = ACTIVED | MODIFIED


class TextAlign(IntEnum):
    LEFT = 0x01
    CENTERED = 0x02
    RIGHT = 0x04
    TOP = 0x08
    MIDDLE = 0x10
    BOTTOM = 0x20

    TEXT_LEFT = MIDDLE | LEFT
    TEXT_CENTERED = MIDDLE | CENTERED
    TEXT_RIGHT = MIDDLE | RIGHT


class EditFlags(IntEnum):
    DEFAULT = 0
    READ_ONLY = 1 << 0
    AUTO_SELECT = 1 << 1
    SIG_ENTER = 1 << 2
    ALLOW_TAB = 1 << 3
    NO_CURSOR = 1 << 4
    SELECTABLE = 1 << 5
    CLIPBOARD = 1 << 6
    CTRL_ENTER_NEWLINE = 1 << 7
    NO_HORIZONTAL_SCROLL = 1 << 8
    ALWAYS_INSERT_MODE = 1 << 9
    MULTILINE = 1 << 10
    GOTO_END_ON_ACTIVATE = 1 << 11


class EditTypes(IntEnum):
    SIMPLE = EditFlags.ALWAYS_INSERT_MODE
    FIELD = (
        SIMPLE.value | EditFlags.SELECTABLE.value | EditFlags.CLIPBOARD.value
    )
    BOX = (
        EditFlags.ALWAYS_INSERT_MODE.value
        | EditFlags.SELECTABLE.value
        | EditFlags.MULTILINE.value
        | EditFlags.ALLOW_TAB.value
        | EditFlags.CLIPBOARD.value
    )
    EDITOR = (
        EditFlags.SELECTABLE.value
        | EditFlags.MULTILINE.value
        | EditFlags.ALLOW_TAB.value
        | EditFlags.CLIPBOARD.value
    )


class EditEvents(IntEnum):
    ACTIVE = 1 << 0
    INACTIVE = 1 << 1
    ACTIVATED = 1 << 2
    DEACTIVATED = 1 << 3
    COMMITED = 1 << 4


class StyleColors(IntEnum):
    TEXT = 0
    WINDOW = 1
    HEADER = 2
    BORDER = 3
    BUTTON = 4
    BUTTON_HOVER = 5
    BUTTON_ACTIVE = 6
    TOGGLE = 7
    TOGGLE_HOVER = 8
    TOGGLE_CURSOR = 9
    SELECT = 10
    SELECT_ACTIVE = 11
    SLIDER = 12
    SLIDER_CURSOR = 13
    SLIDER_CURSOR_HOVER = 14
    SLIDER_CURSOR_ACTIVE = 15
    PROPERTY = 16
    EDIT = 17
    EDIT_CURSOR = 18
    COMBO = 19
    CHART = 20
    CHART_COLOR = 21
    CHART_COLOR_HIGHLIGHT = 22
    SCROLLBAR = 23
    SCROLLBAR_CURSOR = 24
    SCROLLBAR_CURSOR_HOVER = 25
    SCROLLBAR_CURSOR_ACTIVE = 26
    TAB_HEADER = 27
    COUNT = 28


class StyleCursor(IntEnum):
    ARROW = 0
    TEXT = 1
    MOVE = 2
    RESIZE_VERTICAL = 3
    RESIZE_HORIZONTAL = 4
    RESIZE_TOP_LEFT_DOWN_RIGHT = 5
    RESIZE_TOP_RIGHT_DOWN_LEFT = 6
    COUN = 7


class FontCoordType(IntEnum):
    UV = 0
    PIXEL = 1


class FontAtlasFormat(IntEnum):
    ALPHA8 = 0
    RGBA32 = 1


class AllocationType(IntEnum):
    FIXED = 0
    DYNAMIC = 1


class BufferAllocationType(IntEnum):
    FRONT = 0
    BACK = 1
    MAX = 2


class TextEditType(IntEnum):
    SINGLE_LINE = 0
    MULTI_LINE = 1


class TextEditMode(IntEnum):
    VIEW = 0
    INSERT = 1
    REPLACE = 2


class CommandType(IntEnum):
    NOP = 0
    SCISSOR = 1
    LINE = 2
    CURVE = 3
    RECT = 4
    RECT_FILLED = 5
    RECT_MULTI_COLOR = 6
    CIRCLE = 7
    CIRCLE_FILLED = 8
    ARC = 9
    ARC_FILLED = 10
    TRIANGLE = 11
    TRIANGLE_FILLED = 12
    POLYGON = 13
    POLYGON_FILLED = 14
    POLYLINE = 15
    TEXT = 16
    IMAGE = 17
    CUSTOM = 18


class CommandScissor(IntEnum):
    OFF = 0
    ON = 1


class DrawListStroke(IntEnum):
    STROKE_OPEN = 0
    STROKE_CLOSED = 1


class DrawVertexLayoutAttribute(IntEnum):
    POSITION = 0
    COLOR = 1
    TEXCOORD = 2
    ATTRIBUTE_COUNT = 3


class StyleItemType(IntEnum):
    COLOR = 0
    IMAGE = 1


class StyleHeaderAlign(IntEnum):
    LEFT = 0
    RIGHT = 1


class PanelType(IntEnum):
    WINDOW = 1 << 0
    GROUP = 1 << 1
    POPUP = 1 << 2
    CONTEXTUAL = 1 << 4
    COMBO = 1 << 5
    MENU = 1 << 6
    TOOLTIP = 1 << 7


class PanelSet(IntEnum):
    NONBLOCK = (
        PanelType.CONTEXTUAL.value
        | PanelType.COMBO.value
        | PanelType.MENU.value
        | PanelType.TOOLTIP.value
    )
    POPUP = NONBLOCK | PanelType.POPUP.value
    SUB = POPUP | PanelType.GROUP.value


class PanelRowLayoutType(IntEnum):
    DYNAMIC_FIXED = 0
    DYNAMIC_ROW = 1
    DYNAMIC_FREE = 2
    DYNAMIC = 3
    STATIC_FIXED = 4
    STATIC_ROW = 5
    STATIC_FREE = 6
    STATIC = 7
    TEMPLATE = 8
    COUNT = 9


# Window flag constants that are not part of the public PanelFlags enum.
WINDOW_PRIVATE = 1 << 11
WINDOW_DYNAMIC = WINDOW_PRIVATE
WINDOW_ROM = 1 << 12
WINDOW_NOT_INTERACTIVE = WINDOW_ROM | PanelFlags.WINDOW_NO_INPUT.value
WINDOW_HIDDEN = 1 << 13
WINDOW_CLOSED = 1 << 14
WINDOW_MINIMIZED = 1 << 15
WINDOW_REMOVE_ROM = 1 << 16

# Text-edit filter selectors.  Historically these were C function pointers; the
# nanobind build identifies them by an integer id (see filter_table in
# csrc/nuklear_ext.cpp) so no function pointer round-trips through Python.
filter_default = 0
filter_ascii = 1
filter_float = 2
filter_decimal = 3
filter_hex = 4
filter_oct = 5
filter_binary = 6


# because average programmers who are English speakers like Subject-Verb-Object
# word ordering, create an object that holds the nuklear context.
class NuklearContext:
    def __init__(self, ctx):
        self.ctx = ctx

    # Methods with special handling (enums, out-params, tuples) are defined
    # explicitly below. For every OTHER bound function, fall back to calling the
    # raw `_nuklearc.nk_<name>(self.ctx, *args)` -- this auto-exposes the full
    # ~230-function binding surface as `nuklear.<name>(...)` so the generated
    # demos (and callers) can reach functions without a hand-written wrapper.
    def __getattr__(self, name):
        if name.startswith("_") or name == "ctx":
            raise AttributeError(name)
        fn = getattr(_nk, "nk_" + name, None)
        if fn is None:
            raise AttributeError(name)
        ctx = self.ctx
        return lambda *args: fn(ctx, *args)


# --- Context ---------------------------------------------------------------
def _clear(self):
    _nk.nk_clear(self.ctx)


NuklearContext.clear = _clear


# --- Window ----------------------------------------------------------------
def _begin(self, title, bounds, flags):
    return _nk.nk_begin(self.ctx, title, bounds, flags)


NuklearContext.begin = _begin


# if two windows are going to have the same title, you need to provide
# a unique string "name" so that nuklear can identify it
def _begin_titled(self, name, title, bounds, flags):
    return _nk.nk_begin_titled(self.ctx, name, title, bounds, flags)


NuklearContext.begin_titled = _begin_titled


def _end(self):
    _nk.nk_end(self.ctx)


NuklearContext.end = _end


def _item_is_any_active(self):
    """returns if any window or widgets is currently hovered or active"""
    return _nk.nk_item_is_any_active(self.ctx)


NuklearContext.item_is_any_active = _item_is_any_active


def _window_show(self, name, show_state):
    _nk.nk_window_show(self.ctx, name, show_state)


NuklearContext.window_show = _window_show


# --- Layout ----------------------------------------------------------------
def _layout_widget_bounds(self):
    return _nk.nk_layout_widget_bounds(self.ctx)


NuklearContext.layout_widget_bounds = _layout_widget_bounds


def _layout_row_dynamic(self, height, columns):
    _nk.nk_layout_row_dynamic(self.ctx, height, columns)


NuklearContext.layout_row_dynamic = _layout_row_dynamic


def _layout_row_static(self, height, item_width, columns):
    _nk.nk_layout_row_static(self.ctx, height, item_width, columns)


NuklearContext.layout_row_static = _layout_row_static


def _layout_row_begin(self, format, row_height, columns):
    _nk.nk_layout_row_begin(self.ctx, format.value, row_height, columns)


NuklearContext.layout_row_begin = _layout_row_begin


def _layout_row_push(self, ratio_or_width):
    _nk.nk_layout_row_push(self.ctx, ratio_or_width)


NuklearContext.layout_row_push = _layout_row_push


# --- Group -----------------------------------------------------------------
def _group_begin(self, title, flags):
    return _nk.nk_group_begin(self.ctx, title, flags.value)


NuklearContext.group_begin = _group_begin


def _group_end(self):
    return _nk.nk_group_end(self.ctx)


NuklearContext.group_end = _group_end


# --- Tree ------------------------------------------------------------------
# The widget-id hash is the caller's source location (filename + line number).
def __tree_push__(ctx, theType, title, state):
    (filename, line_number, function_name, lines, index) = callerFrameInfo()
    return _nk.nk_tree_push_hashed(
        ctx, theType, title, state, filename, len(filename), line_number
    )


def _tree_push(self, theType, title, state):
    return __tree_push__(self.ctx, theType.value, title, state.value)


NuklearContext.tree_push = _tree_push


def __tree_push_id__(ctx, theType, title, state, id):
    (filename, line_number, function_name, lines, index) = callerFrameInfo()
    return _nk.nk_tree_push_hashed(
        ctx, theType, title, state, filename, len(filename), id
    )


def _tree_push_id(self, theType, title, state, id):
    return __tree_push_id__(self.ctx, theType, title, state, id)


NuklearContext.tree_push_id = _tree_push_id


def _tree_pop(self):
    _nk.nk_tree_pop(self.ctx)


NuklearContext.tree_pop = _tree_pop


def _tree_state_push(self, tree_type, title, state):
    # returns (ret, new_state_value)
    return _nk.nk_tree_state_push(self.ctx, tree_type.value, title, state.value)


NuklearContext.tree_state_push = _tree_state_push


# --- Menu ------------------------------------------------------------------
def _menubar_begin(self):
    _nk.nk_menubar_begin(self.ctx)


NuklearContext.menubar_begin = _menubar_begin


def _menubar_end(self):
    _nk.nk_menubar_end(self.ctx)


NuklearContext.menubar_end = _menubar_end


def _menu_begin_label(self, text, align, size):
    return _nk.nk_menu_begin_label(self.ctx, text, align.value, size)


NuklearContext.menu_begin_label = _menu_begin_label


def _menu_item_label(self, label, align):
    return _nk.nk_menu_item_label(self.ctx, label, align.value)


NuklearContext.menu_item_label = _menu_item_label


def _menu_end(self):
    _nk.nk_menu_end(self.ctx)


NuklearContext.menu_end = _menu_end


# --- Labels / text ---------------------------------------------------------
def _label(self, text, alignment):
    _nk.nk_label(self.ctx, text, alignment.value)


NuklearContext.label = _label


def _label_colored(self, text, align, color):
    _nk.nk_label_colored(self.ctx, text, align.value, color)


NuklearContext.label_colored = _label_colored


def _label_wrap(self, text):
    _nk.nk_label_wrap(self.ctx, text)


NuklearContext.label_wrap = _label_wrap


def _text(self, text, length, alignment):
    _nk.nk_text(self.ctx, text, length, alignment.value)


NuklearContext.text = _text


def _get_text_width(self, s):
    return _nk.nkWrapper_get_text_width(self.ctx, s)


NuklearContext.get_text_width = _get_text_width


# --- Buttons ---------------------------------------------------------------
def _button_label(self, title, active=False):
    if active:
        return _nk.nk_button_label(self.ctx, title)
    else:
        return _nk.nkWrapper_button_label_active(self.ctx, title)


NuklearContext.button_label = _button_label


def _button_color(self, color):
    return _nk.nk_button_color(self.ctx, color)


NuklearContext.button_color = _button_color


def _button_symbol(self, symbol):
    return _nk.nk_button_symbol(self.ctx, symbol.value)


NuklearContext.button_symbol = _button_symbol


def _button_symbol_label(self, symbol, label, align):
    return _nk.nk_button_symbol_label(
        self.ctx, symbol.value, label, align.value
    )


NuklearContext.button_symbol_label = _button_symbol_label


def _button_set_behavior(self, behavior):
    _nk.nk_button_set_behavior(self.ctx, behavior.value)


NuklearContext.button_set_behavior = _button_set_behavior


# --- Checkbox / option / selectable ----------------------------------------
def _checkbox_label(self, text, active):
    # returns (wasModified, active)
    return _nk.nk_checkbox_label(self.ctx, text, active)


NuklearContext.checkbox_label = _checkbox_label


def _option_label(self, label, active):
    return _nk.nk_option_label(self.ctx, label, active)


NuklearContext.option_label = _option_label


def _selectable_label(self, label, align, value):
    # returns (wasModified, value)
    return _nk.nk_selectable_label(self.ctx, label, align.value, value)


NuklearContext.selectable_label = _selectable_label


# --- Sliders / progress / properties ---------------------------------------
def _slider_float(self, minV, value, maxV, step):
    return _nk.nk_slider_float(self.ctx, minV, value, maxV, step)


NuklearContext.slider_float = _slider_float


def _slider_int(self, minV, value, maxV, step):
    return _nk.nk_slider_int(self.ctx, minV, value, maxV, step)


NuklearContext.slider_int = _slider_int


def _slide_int(self, minV, value, maxV, step):
    return _nk.nk_slide_int(self.ctx, minV, value, maxV, step)


NuklearContext.slide_int = _slide_int


def _progress(self, cur, max, is_modifyable):
    return _nk.nk_progress(self.ctx, cur, max, is_modifyable.value)


NuklearContext.progress = _progress


def _property_int(self, name, minV, val, maxV, step, inc_per_pixel):
    return _nk.nk_property_int(
        self.ctx, name, minV, val, maxV, step, inc_per_pixel
    )


NuklearContext.property_int = _property_int


def _property_float(self, name, minV, val, maxV, step, inc_per_pixel):
    return _nk.nk_property_float(
        self.ctx, name, minV, val, maxV, step, inc_per_pixel
    )


NuklearContext.property_float = _property_float


def _propertyi(self, name, minVal, val, maxVal, step, inc_per_pixel):
    return _nk.nk_propertyi(
        self.ctx, name, minVal, val, maxVal, step, inc_per_pixel
    )


NuklearContext.propertyi = _propertyi


def _propertyf(self, name, minVal, val, maxVal, step, inc_per_pixel):
    return _nk.nk_propertyf(
        self.ctx, name, minVal, val, maxVal, step, inc_per_pixel
    )


NuklearContext.propertyf = _propertyf


# --- Edit ------------------------------------------------------------------
def _edit_string(self, flags, memory, length, maxV, filterF):
    # returns (event_flags, new_text).  `memory` is the current text (str);
    # `length`/`maxV` bound the buffer; `filterF` is one of the filter_* ids.
    # `flags` may be an int, an EditTypes/EditFlags member, or a nested enum --
    # coerce to the underlying int either way.
    while hasattr(flags, "value"):
        flags = flags.value
    text = (
        memory.decode()
        if isinstance(memory, (bytes, bytearray))
        else str(memory)
    )
    return _nk.nk_edit_string(self.ctx, int(flags), text, maxV, filterF)


NuklearContext.edit_string = _edit_string


# --- Combo -----------------------------------------------------------------
def _combo(self, items, selected, item_height, size):
    return _nk.nk_combo(self.ctx, list(items), selected, item_height, size)


NuklearContext.combo = _combo


def _combo_begin_color(self, color, size):
    return _nk.nk_combo_begin_color(self.ctx, color, size)


NuklearContext.combo_begin_color = _combo_begin_color


def _combo_end(self):
    return _nk.nk_combo_end(self.ctx)


NuklearContext.combo_end = _combo_end


# --- Contextual ------------------------------------------------------------
def _contextual_begin(self, flags, size, triggerBounds):
    return _nk.nk_contextual_begin(self.ctx, flags, size, triggerBounds)


NuklearContext.contextual_begin = _contextual_begin


def _contextual_item_label(self, text, align):
    return _nk.nk_contextual_item_label(self.ctx, text, align.value)


NuklearContext.contextual_item_label = _contextual_item_label


def _contextual_end(self):
    return _nk.nk_contextual_end(self.ctx)


NuklearContext.contextual_end = _contextual_end


# --- Tooltip / popup -------------------------------------------------------
def _tooltip(self, text):
    _nk.nk_tooltip(self.ctx, text)


NuklearContext.tooltip = _tooltip


def _popup_begin(self, theType, title, flags, rect):
    return _nk.nk_popup_begin(self.ctx, theType.value, title, flags.value, rect)


NuklearContext.popup_begin = _popup_begin


def _popup_end(self):
    return _nk.nk_popup_end(self.ctx)


NuklearContext.popup_end = _popup_end


# --- Chart -----------------------------------------------------------------
def _chart_begin(self, chart_type, count, minV, maxV):
    return _nk.nk_chart_begin(self.ctx, chart_type.value, count, minV, maxV)


NuklearContext.chart_begin = _chart_begin


def _chart_add_slot(self, chart_type, count, minV, maxV):
    _nk.nk_chart_add_slot(self.ctx, chart_type.value, count, minV, maxV)


NuklearContext.chart_add_slot = _chart_add_slot


def _chart_push(self, value):
    return _nk.nk_chart_push(self.ctx, value)


NuklearContext.chart_push = _chart_push


def _chart_push_slot(self, val, slot):
    return _nk.nk_chart_push_slot(self.ctx, val, slot)


NuklearContext.chart_push_slot = _chart_push_slot


def _chart_end(self):
    return _nk.nk_chart_end(self.ctx)


NuklearContext.chart_end = _chart_end


# --- Color -----------------------------------------------------------------
def _color_picker(self, color, format):
    return _nk.nk_color_picker(self.ctx, color, format.value)


NuklearContext.color_picker = _color_picker


def _rgb_cf(self, colorf):
    return _nk.nk_rgb_cf(colorf)


NuklearContext.rgb_cf = _rgb_cf


# --- Widget bounds ---------------------------------------------------------
def _widget_bounds(self):
    return _nk.nk_widget_bounds(self.ctx)


NuklearContext.widget_bounds = _widget_bounds


def _widget_width(self):
    return _nk.nk_widget_width(self.ctx)


NuklearContext.widget_width = _widget_width


# --- Style stack pops ------------------------------------------------------
def _style_pop_color(self):
    return _nk.nk_style_pop_color(self.ctx)


NuklearContext.style_pop_color = _style_pop_color


def _style_pop_flags(self):
    return _nk.nk_style_pop_flags(self.ctx)


NuklearContext.style_pop_flags = _style_pop_flags


def _style_pop_float(self):
    return _nk.nk_style_pop_float(self.ctx)


NuklearContext.style_pop_float = _style_pop_float


def _style_pop_font(self):
    return _nk.nk_style_pop_font(self.ctx)


NuklearContext.style_pop_font = _style_pop_font


def _style_pop_vec2(self):
    return _nk.nk_style_pop_vec2(self.ctx)


NuklearContext.style_pop_vec2 = _style_pop_vec2


def _style_pop_style_item(self):
    return _nk.nk_style_pop_style_item(self.ctx)


NuklearContext.style_pop_style_item = _style_pop_style_item


# --- nkWrapper_* shims -----------------------------------------------------
def _set_style_window_header_align(self, header_align):
    _nk.nkWrapper_context_set_style_window_header_align(
        self.ctx, header_align.value
    )


NuklearContext.set_style_window_header_align = _set_style_window_header_align


def _input_is_mouse_hovering_rect(self, bounds):
    return _nk.nkWrapper_input_is_mouse_hovering_rect(self.ctx, bounds)


NuklearContext.input_is_mouse_hovering_rect = _input_is_mouse_hovering_rect


def _style_push_window_spacing(self, vec2):
    return _nk.nkWrapper_style_push_window_spacing(self.ctx, vec2)


NuklearContext.style_push_window_spacing = _style_push_window_spacing


def _style_push_button_rounding(self, f):
    return _nk.nkWrapper_style_push_button_rounding(self.ctx, f)


NuklearContext.style_push_button_rounding = _style_push_button_rounding


# --- Layout-row context manager (protects the ratio list across the call) ---
class LayoutRow:
    def __init__(self, ctx, layout_format, height, ratio):
        self.ctx = ctx
        _nk.nk_layout_row(
            self.ctx, layout_format.value, height, [float(r) for r in ratio]
        )

    def __enter__(self):
        pass

    def __exit__(self, type, value, traceback):
        pass
