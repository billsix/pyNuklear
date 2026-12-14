#!/usr/bin/env python3
# Copyright (c) 2017-2018 William Emerison Six -- MIT (see LICENSE)
"""Generate the bulk of pyNuklear's nanobind function bindings from nuklear.h.

This parses ``contrib/nuklear/nuklear.h`` with libclang and emits one
``m.def(...)`` per *auto-bindable* Nuklear function into
``csrc/nuklear_ext_generated.inc``, which ``csrc/nuklear_ext.cpp`` ``#include``s
inside its ``NB_MODULE``.

"Auto-bindable" means every parameter and the return type is something we can
map mechanically:

  * scalars (int/uint/float/short/... and Nuklear's fixed-width typedefs),
  * ``const char*`` / ``char*`` strings,
  * the value structs we bind as ``nb::class_`` (nk_color, nk_colorf, nk_vec2,
    nk_vec2i, nk_rect, nk_recti, nk_scroll),
  * ``struct nk_context*``,
  * any ``enum nk_*`` (passed from Python as an int, cast back at the call site).

Functions that need anything else -- pointer out-params, ``char**``, other
structs by value, callbacks, varargs -- are skipped here and handled by the
curated overrides hand-written in ``nuklear_ext.cpp`` (see OVERRIDES below).
Run ``python tools/gen_bindings.py`` (or ``make generate``); ``make
check-generated`` asserts the output is up to date.
"""

import os
import sys

import clang.cindex as ci
from clang.cindex import CursorKind, TypeKind

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HEADER = os.path.join(ROOT, "contrib", "nuklear", "nuklear.h")
OUT = os.path.join(ROOT, "csrc", "nuklear_ext_generated.inc")

NK_DEFS = [
    "NK_INCLUDE_FIXED_TYPES",
    "NK_INCLUDE_STANDARD_IO",
    "NK_INCLUDE_STANDARD_VARARGS",
    "NK_INCLUDE_DEFAULT_ALLOCATOR",
    "NK_INCLUDE_VERTEX_BUFFER_OUTPUT",
    "NK_INCLUDE_FONT_BAKING",
    "NK_INCLUDE_DEFAULT_FONT",
]

# Value structs we bind as nb::class_ in nuklear_ext.cpp.  Four of them collide
# with same-named Nuklear constructor functions, so we use aliases everywhere.
STRUCT_ALIAS = {
    "nk_color": "NkColor",
    "nk_colorf": "NkColorf",
    "nk_vec2": "NkVec2",
    "nk_vec2i": "NkVec2i",
    "nk_rect": "NkRect",
    "nk_recti": "NkRecti",
    "nk_scroll": "NkScroll",
}

# Functions handled by curated overrides in nuklear_ext.cpp -- never emit them
# here (they all have pointer/vector params so they would be skipped anyway,
# but listing them keeps the contract explicit and guards against drift).
OVERRIDES = {
    "nk_layout_row",
    "nk_tree_state_push",
    "nk_checkbox_label",
    "nk_selectable_label",
    "nk_slider_float",
    "nk_slider_int",
    "nk_progress",
    "nk_property_int",
    "nk_property_float",
    "nk_edit_string",
    "nk_combo",
    "nk_labelf",
}

SCALAR_CPP = {
    TypeKind.INT: "int",
    TypeKind.UINT: "unsigned",
    TypeKind.SHORT: "short",
    TypeKind.USHORT: "unsigned short",
    TypeKind.LONG: "long",
    TypeKind.ULONG: "unsigned long",
    TypeKind.LONGLONG: "long long",
    TypeKind.ULONGLONG: "unsigned long long",
    TypeKind.FLOAT: "float",
    TypeKind.DOUBLE: "double",
    TypeKind.CHAR_S: "char",
    TypeKind.SCHAR: "signed char",
    TypeKind.UCHAR: "unsigned char",
    TypeKind.BOOL: "bool",
}


class Unbindable(Exception):
    pass


def describe(t):
    """Map a clang Type to (cpp_param_type, needs_enum_cast_to_or_None).

    Raises Unbindable for anything we don't auto-handle.
    """
    # va_list (variadic helpers) -- never auto-bind
    if "va_list" in t.spelling or "__va_list_tag" in t.spelling:
        raise Unbindable("va_list")
    if t.kind == TypeKind.ENUM:
        return "int", "enum " + t.get_declaration().spelling
    if t.kind == TypeKind.ELABORATED:
        return describe(t.get_named_type())
    if t.kind == TypeKind.TYPEDEF:
        # an enum hidden behind a typedef
        canon = t.get_canonical()
        if canon.kind == TypeKind.ENUM:
            return "int", "enum " + canon.get_declaration().spelling
        return describe(canon)
    if t.kind == TypeKind.POINTER:
        pointee = t.get_pointee()
        pc = pointee.get_canonical()
        # Only a *const char\** is treated as an input string. Plain `char*`
        # (output buffers) and `nk_byte*`/`unsigned char*` are NOT auto-bound --
        # writing into a Python str's buffer would be unsafe, and byte buffers
        # aren't strings. Those functions fall through to skip/override.
        if (
            pc.kind in (TypeKind.CHAR_S, TypeKind.SCHAR)
            and pointee.is_const_qualified()
        ):
            return "const char *", None
        decl = pointee.get_declaration()
        if decl is not None and decl.spelling == "nk_context":
            return "nk_context *", None
        raise Unbindable("pointer to " + pointee.spelling)
    can = t.get_canonical()
    if can.kind == TypeKind.RECORD:
        nm = can.get_declaration().spelling
        if nm in STRUCT_ALIAS:
            return STRUCT_ALIAS[nm], None
        raise Unbindable("struct " + nm)
    if can.kind in SCALAR_CPP:
        return SCALAR_CPP[can.kind], None
    raise Unbindable(str(can.kind))


def emit_function(cur):
    """Return the m.def(...) line for cur, or None if not auto-bindable."""
    name = cur.spelling
    if name in OVERRIDES:
        return None
    if cur.type.is_function_variadic():
        return None
    # return type
    rt = cur.result_type
    ret_void = rt.kind == TypeKind.VOID
    if not ret_void:
        try:
            describe(rt)  # ensure the return type is representable
        except Unbindable:
            # string returns can be null -> skip to stay safe
            return None
    # The `...fv` variadic-helper siblings take a va_list. We don't include
    # <stdarg.h>, so clang parses that param as implicit-int named "va_list";
    # either way we never want to auto-bind these.
    if any(a.spelling == "va_list" for a in cur.get_arguments()):
        return None
    params, callargs = [], []
    for i, arg in enumerate(cur.get_arguments()):
        try:
            cpp, cast = describe(arg.type)
        except Unbindable:
            return None
        pn = "a%d" % i
        params.append("%s %s" % (cpp, pn))
        if cast and cast.startswith("enum "):
            callargs.append("(%s)%s" % (cast, pn))
        elif cast == "char*":
            callargs.append("(char*)%s" % pn)
        else:
            callargs.append(pn)
    body = "%s(%s)" % (name, ", ".join(callargs))
    if ret_void:
        lam = "[](%s) { %s; }" % (", ".join(params), body)
    else:
        lam = "[](%s) { return %s; }" % (", ".join(params), body)
    return '    m.def("%s", %s);' % (name, lam)


def main():
    if not os.path.exists(HEADER):
        sys.exit("nuklear.h not found at " + HEADER)
    # Use the system libclang if the default resolution fails.
    try:
        ci.Index.create()
    except ci.LibclangError:
        for cand in ("/usr/lib64/libclang.so", "/usr/lib/libclang.so"):
            if os.path.exists(cand):
                ci.Config.set_library_file(cand)
                break
    index = ci.Index.create()
    args = ["-x", "c", "-I", os.path.dirname(HEADER)] + [
        "-D" + d for d in NK_DEFS
    ]
    tu = index.parse(HEADER, args=args)

    lines, skipped = {}, 0
    for c in tu.cursor.walk_preorder():
        if c.kind != CursorKind.FUNCTION_DECL:
            continue
        if not c.spelling.startswith("nk_"):
            continue
        out = emit_function(c)
        if out is None:
            skipped += 1
            continue
        lines[c.spelling] = (
            out  # dedup by name (last decl wins; identical anyway)
        )

    body = "\n".join(lines[n] for n in sorted(lines))
    text = (
        "// GENERATED by tools/gen_bindings.py from contrib/nuklear/nuklear.h\n"
        "// DO NOT EDIT BY HAND. Regenerate with `make generate`.\n"
        "// Auto-bound simple functions: %d  (complex/curated ones live in\n"
        "// nuklear_ext.cpp; see tools/gen_bindings.py OVERRIDES).\n"
        "%s\n"
    ) % (len(lines), body)
    with open(OUT, "w") as f:
        f.write(text)
    print(
        "wrote %s: %d auto-bound functions (%d skipped)"
        % (os.path.relpath(OUT, ROOT), len(lines), skipped)
    )


if __name__ == "__main__":
    main()
