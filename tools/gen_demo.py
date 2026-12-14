#!/usr/bin/env python3
# Copyright (c) 2017-2018 William Emerison Six -- MIT (see LICENSE)
"""Transliterate a Nuklear C example into a Python demo using pyNuklear.

This is the companion to tools/gen_bindings.py.  Where that tool parses C
*declarations* (the API) to make bindings, this one parses C *statements* (an
example program body) and rewrites them into Python that drives the generated
bindings -- so the hand-ported demos (overview.py, ...) can instead be generated
and kept in sync with upstream.

Scope: the immediate-mode-GUI subset the Nuklear examples actually use --
`nk_*` calls, if/else/for/while/continue/break/return, scalar+string locals,
assignments, arithmetic/comparison, `nk_rect(...)`/`nk_vec2(...)` struct literals,
and `NK_*` enum/flag constants.  Anything outside that subset (pointer aliasing,
char buffers, switch, sprintf-into-buffer, ...) is emitted as a clearly marked
``# UNSUPPORTED:`` line carrying the original C source -- never as silently-wrong
Python.  A coverage report is printed to stderr.

Usage:  python tools/gen_demo.py <example.c> <function_name> [-o out.py]
"""

import argparse
import builtins
import keyword
import os
import re
import sys

import clang.cindex as ci
from clang.cindex import CursorKind, StorageClass, TypeKind

_RESERVED = set(dir(builtins))


def pyname(name):
    """Avoid colliding with Python keywords (a C var `in`) or builtins the
    transpiler emits as calls (a C var `len` would shadow `len()`)."""
    return (
        name + "_" if (keyword.iskeyword(name) or name in _RESERVED) else name
    )


# ---- C nk_* name -> Python mapping -----------------------------------------
# Most calls map nk_foo(ctx, args...) -> nuklear.foo(args...) (ctx dropped).
# A few constructors map onto the re-exported struct types / module helpers.
STRUCT_CTORS = {
    "nk_rect": "nk.Rect",
    "nk_recti": "nk.Recti",
    "nk_vec2": "nk.Vec2",
    "nk_vec2i": "nk.Vec2i",
    "nk_rgb": "nk.Color",
    "nk_rgba": "nk.Color",
}
# Record tag -> Python struct type, for modelling `static struct nk_color c = {…}`
# locals as a persisted instance (fields are def_rw / mutable in the bindings).
STRUCT_TYPE_MAP = {
    "nk_color": "nk.Color",
    "nk_colorf": "nk.ColorF",
    "nk_vec2": "nk.Vec2",
    "nk_vec2i": "nk.Vec2i",
    "nk_rect": "nk.Rect",
    "nk_recti": "nk.Recti",
}
# <limits.h>/<float.h> macros expand to an INTEGER_LITERAL whose *source text* is
# still the macro name -- map the common ones to their value.
C_LIMITS = {
    "INT_MAX": "2147483647",
    "INT_MIN": "(-2147483648)",
    "UINT_MAX": "4294967295",
    "SHRT_MAX": "32767",
    "SHRT_MIN": "(-32768)",
    "USHRT_MAX": "65535",
    "CHAR_MAX": "127",
    "CHAR_MIN": "(-128)",
    "UCHAR_MAX": "255",
    "LONG_MAX": "9223372036854775807",
}
# C library calls we can render directly.
LIBC = {
    "fabs": "abs",
    "abs": "abs",
    "sqrt": "math.sqrt",
    "sin": "math.sin",
    "cos": "math.cos",
    "pow": "pow",
    "strlen": "len",
    "atof": "float",
    "atoi": "int",
}

# Out-parameter widgets: in C they return a "changed" flag and write the new value
# through a pointer arg; pyNuklear's wrappers return a tuple (or just the value)
# instead. `out` is the 0-based index (incl. ctx) of the `&value` arg; `ret` is
# how the Python wrapper returns. These mirror gen_bindings.py's OVERRIDES and the
# NuklearContext method signatures in nuklear.py.
#   C:  nk_checkbox_label(ctx, "x", &v)
#   py: (_changed, v) = nuklear.checkbox_label("x", v)
OUTPARAM = {
    "nk_checkbox_label": {"out": 2, "method": "checkbox_label", "ret": "tuple"},
    "nk_selectable_label": {
        "out": 3,
        "method": "selectable_label",
        "ret": "tuple",
    },
    "nk_slider_int": {"out": 2, "method": "slider_int", "ret": "tuple"},
    "nk_slider_float": {"out": 2, "method": "slider_float", "ret": "tuple"},
    "nk_progress": {"out": 1, "method": "progress", "ret": "tuple"},
    "nk_property_int": {"out": 3, "method": "property_int", "ret": "value"},
    "nk_property_float": {"out": 3, "method": "property_float", "ret": "value"},
}


class Unsupported(Exception):
    pass


class Transpiler:
    def __init__(self, tu, src_bytes, const_map):
        self.tu = tu
        self.src = src_bytes
        self.consts = const_map
        self.out = []
        self.unsupported = 0
        self.stmts = 0
        # Names whose declaration was flagged (pointer/array/struct locals). Any
        # later statement that *reads* one of these is flagged too, so the demo
        # degrades gracefully (skips that widget) instead of NameError-crashing.
        self.undefined = set()
        # `static` locals must persist across frames (Python re-runs the demo
        # function every frame). We stash them in the function's __dict__ (`_st`)
        # and box scalars as 1-element lists so pointers (`double *current=&a`)
        # can alias them. self.statics: pykey -> 'scalar' | 'array' | 'list' |
        # 'struct' | 'pointer' | 'bad'. A `pykey` is a *scope-unique* Python name
        # (the C name, suffixed `_2`, `_3`, … when the same identifier is declared
        # in sibling scopes -- overview.c has five different `static int
        # selected[...]`). References resolve to a pykey via the referenced decl's
        # USR (static_key_by_usr); bare-text atoms (`&check`) fall back by name.
        self.statics = {}
        self.static_decls = {}
        self.static_live = set()
        self.static_key_by_usr = {}
        self.static_key_by_name = {}
        self.func_name = None
        # char-array locals rendered as Python strings (display buffers).
        self.char_buffers = set()
        # nk_* functions actually bound in the extension (calls to unbound ones,
        # e.g. checkbox_flags_label/knob, are flagged so the demo skips them).
        self.bound = set()
        # source offsets of clang parse errors (e.g. a symbol used by a newer
        # upstream example but absent from the vendored nuklear.h). Statements
        # overlapping an error are flagged -- clang's recovery mangles them
        # (drops args, etc.), so they can't be trusted.
        self.error_offsets = []

    # -- source helpers --
    def text(self, node):
        e = node.extent
        return self.src[e.start.offset : e.end.offset].decode(
            "utf-8", "replace"
        )

    def emit(self, indent, line):
        self.out.append("    " * indent + line)

    def unsup(self, indent, node, why=""):
        self.unsupported += 1
        snippet = " ".join(self.text(node).split())
        if len(snippet) > 90:
            snippet = snippet[:87] + "..."
        tag = "  (%s)" % why if why else ""
        self.emit(indent, "# UNSUPPORTED%s: %s" % (tag, snippet))

    # -- widget-id macros (nk_tree_push*) -----------------------------------
    # These are #define macros that expand to nk_tree_push_hashed(...) with the
    # caller's file/line as the hash. The expanded AST is mangled, but they map
    # 1:1 onto pyNuklear's tree_push/tree_push_id (which redo that hash in
    # Python via callerFrameInfo). Detect + translate from source text.
    def _tree_macro(self, node):
        raw = self.text(node)
        m = re.match(r"\s*(nk_tree_push_id|nk_tree_push)\b", raw)
        if not m:
            return None
        name = m.group(1)
        i = raw.find("(")
        depth = 0
        j = i
        while j < len(raw):
            if raw[j] == "(":
                depth += 1
            elif raw[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        parts = self._split_args(raw[i + 1 : j])
        if name == "nk_tree_push" and len(parts) == 4:
            _ctx, ty, title, state = parts
            return "nuklear.tree_push(%s, %s, %s)" % (
                self._enum(ty),
                title.strip(),
                self._enum(state),
            )
        if name == "nk_tree_push_id" and len(parts) == 5:
            _ctx, ty, title, state, idn = parts
            return "nuklear.tree_push_id(%s, %s, %s, %s)" % (
                self._enum(ty),
                title.strip(),
                self._enum(state),
                idn.strip(),
            )
        raise Unsupported("tree_push arity")

    @staticmethod
    def _split_args(s):
        out, depth, cur, q = [], 0, [], None
        for ch in s:
            if q:
                cur.append(ch)
                if ch == q:
                    q = None
                continue
            if ch in "\"'":
                q = ch
                cur.append(ch)
            elif ch in "([{":
                depth += 1
                cur.append(ch)
            elif ch in ")]}":
                depth -= 1
                cur.append(ch)
            elif ch == "," and depth == 0:
                out.append("".join(cur))
                cur = []
            else:
                cur.append(ch)
        if cur:
            out.append("".join(cur))
        return out

    def _enum(self, c_text):
        """Render an NK_* constant as its Python enum *object* (no .value)."""
        c_text = c_text.strip()
        sym = self.consts.get(c_text)
        if sym:
            return sym[: -len(".value")] if sym.endswith(".value") else sym
        raise Unsupported("enum " + c_text)

    # -- expression rendering (returns a Python expression string) --
    def expr(self, node):
        k = node.kind
        macro = self._tree_macro(node)
        if macro is not None:
            return macro
        if k == CursorKind.PAREN_EXPR:
            ch = list(node.get_children())
            if len(ch) == 1:
                return "(%s)" % self.expr(ch[0])
            raise Unsupported("paren")
        if k == CursorKind.UNEXPOSED_EXPR:
            ch = list(node.get_children())
            if len(ch) == 1:
                return self._narrow(node, ch[0], self.expr(ch[0]))
            # clang often represents a call as a multi-child UNEXPOSED_EXPR
            # (callee, args...) rather than a CALL_EXPR.
            if len(ch) >= 1 and self._callee_name(ch[0]):
                return self._call_from(ch[0], ch[1:])
            # A *childless* UNEXPOSED_EXPR is a bare lvalue/ref clang didn't expand
            # (e.g. the `check` in `&check`); render it from its source text if it's
            # a simple atom.
            if not ch:
                return self._atom(self.text(node).strip())
            raise Unsupported("unexposed")
        if k == CursorKind.INTEGER_LITERAL:
            txt = self.text(node).strip()
            if not txt:
                return "0"
            if txt in C_LIMITS:
                return C_LIMITS[txt]
            m = re.match(r"^(0[xX][0-9a-fA-F]+|\d+)[uUlL]*$", txt)
            if m:  # strip C integer suffixes (1000L, 0xFFu, ...)
                return m.group(1)
            raise Unsupported("int literal %r" % txt)
        if k == CursorKind.FLOATING_LITERAL:
            return (self.text(node) or "0.0").rstrip("fF")
        if k == CursorKind.STRING_LITERAL:
            return self.text(node)
        if k == CursorKind.CHARACTER_LITERAL:
            # C chars are ints; represent as ord('x') so arithmetic/comparison
            # (`c - '0'`, `prev == '+'`) works.
            return "ord(%s)" % self.text(node)
        if k == CursorKind.DECL_REF_EXPR:
            nm = node.spelling
            ref = node.referenced
            if nm.startswith("NK_"):
                sym = self.consts.get(nm)
                if sym:
                    return sym
                # a valid enum constant not in the symbolic map -> its int value;
                # an UNRESOLVED NK_* (a newer upstream symbol absent from the
                # vendored nuklear.h) must be flagged, never emitted bare/empty.
                if (
                    ref is not None
                    and ref.kind == CursorKind.ENUM_CONSTANT_DECL
                ):
                    return str(ref.enum_value)
                raise Unsupported("unresolved %s" % nm)
            if nm in ("nk_true", "true"):
                return "1"
            if nm in ("nk_false", "false"):
                return "0"
            sk = self._static_key(
                node
            )  # precise: via the referenced decl's USR
            if sk is not None:
                return self._static_ref(sk)
            # text-edit filter functions are integer ids in pyNuklear
            if nm.startswith("nk_filter_"):
                return "nk." + nm[len("nk_") :]
            # A bare `ctx` reference (e.g. `ctx->style.window…`) has no Python
            # equivalent -- pyNuklear exposes no general style-field API, and the
            # wrapper object is `nuklear`, not `ctx`. Flag rather than emit a line
            # that would NameError at runtime.
            if nm == "ctx":
                raise Unsupported("ctx reference")
            if pyname(nm) in self.undefined:
                raise Unsupported("uses undefined %s" % nm)
            if ref is not None:
                # A demo's own enum constant (e.g. THEME_WHITE, MENU_FILE) ->
                # its integer value (only NK_* get the nice symbolic form above).
                if ref.kind == CursorKind.ENUM_CONSTANT_DECL:
                    return str(ref.enum_value)
                # A file-level global/static (e.g. node_editor's `nodeEditor`
                # struct) has no transpiled Python equivalent -> flag it.
                sp = ref.semantic_parent
                if (
                    ref.kind == CursorKind.VAR_DECL
                    and sp is not None
                    and sp.kind == CursorKind.TRANSLATION_UNIT
                ):
                    raise Unsupported("global var %s" % nm)
            return pyname(nm)
        if (
            k == CursorKind.BINARY_OPERATOR
            or k == CursorKind.COMPOUND_ASSIGNMENT_OPERATOR
        ):
            ch = list(node.get_children())
            op = self._binop(node, ch)
            lhs, rhs = self.expr(ch[0]), self.expr(ch[1])
            # C integer division truncates -> Python `//`.
            if op == "/" and self._is_int_type(node.type):
                op = "//"
            # Pointer identity comparison (`current != &b`) -> `is`/`is not`
            # (our pointers/boxes are lists; `==` would compare contents).
            if op in ("==", "!=") and (
                self._is_box(ch[0]) or self._is_box(ch[1])
            ):
                op = "is" if op == "==" else "is not"
            return "%s %s %s" % (lhs, op, rhs)
        if k == CursorKind.UNARY_OPERATOR:
            return self._unop(node)
        if k == CursorKind.CALL_EXPR:
            return self.call(node)
        if k == CursorKind.CSTYLE_CAST_EXPR or k == CursorKind.UNEXPOSED_EXPR:
            ch = list(node.get_children())
            if ch:
                return self._narrow(node, ch[-1], self.expr(ch[-1]))
        if k == CursorKind.CONDITIONAL_OPERATOR:
            ch = list(node.get_children())
            return "(%s if %s else %s)" % (
                self.expr(ch[1]),
                self.expr(ch[0]),
                self.expr(ch[2]),
            )
        if k == CursorKind.ARRAY_SUBSCRIPT_EXPR:
            ch = list(node.get_children())
            sub = "%s[%s]" % (self.expr(ch[0]), self.expr(ch[1]))
            # indexing a char array yields a C char (int) -> ord() so it composes
            # with arithmetic; `&arr[i]` (handled in _unop) keeps the string form.
            if self._is_char_type(node.type):
                return "ord(%s)" % sub
            return sub
        if k == CursorKind.MEMBER_REF_EXPR:
            ch = list(node.get_children())
            base = self.expr(ch[0]) if ch else ""
            return "%s.%s" % (base, node.spelling)
        raise Unsupported(str(k))

    def _atom(self, raw):
        """Render a simple source atom (identifier / NK_ const / number / char/
        string literal) to Python; fail loud on anything more complex."""
        if not raw:
            raise Unsupported("empty atom")
        if raw.startswith("NK_"):
            return self.const(raw)
        if raw in ("nk_true", "true"):
            return "1"
        if raw in ("nk_false", "false"):
            return "0"
        if re.fullmatch(r"[A-Za-z_]\w*", raw):
            # resolve identifiers the same way DECL_REF does (statics, undefined,
            # ctx, filters) -- a childless UNEXPOSED node reaches here.
            if raw == "ctx":
                raise Unsupported("ctx reference")
            p = pyname(raw)
            if (
                p in self.static_key_by_name
            ):  # bare-text ref -> last decl of name
                return self._static_ref(self.static_key_by_name[p])
            if p in self.undefined:
                raise Unsupported("uses undefined %s" % raw)
            if raw.startswith("nk_filter_"):
                return "nk." + raw[len("nk_") :]
            return p
        if re.fullmatch(r"-?\d+", raw):
            return raw
        if re.fullmatch(r"-?\d*\.\d+[fF]?", raw):
            return raw.rstrip("fF")
        if re.fullmatch(r"'(\\.|[^'])'", raw) or re.fullmatch(
            r'"(\\.|[^"])*"', raw
        ):
            return raw
        raise Unsupported("atom %r" % raw[:24])

    def _has_string(self, node):
        if node.kind == CursorKind.STRING_LITERAL:
            return True
        return any(self._has_string(c) for c in node.get_children())

    def const(self, nkname):
        sym = self.consts.get(nkname)
        if sym:
            return sym
        raise Unsupported("constant " + nkname)

    ALLOWED_BINOPS = {
        "+",
        "-",
        "*",
        "/",
        "%",
        "==",
        "!=",
        "<",
        ">",
        "<=",
        ">=",
        "&",
        "|",
        "^",
        "<<",
        ">>",
        "=",
        "+=",
        "-=",
        "*=",
        "/=",
        "%=",
        "&=",
        "|=",
        "^=",
        "<<=",
        ">>=",
        "and",
        "or",
    }

    def _binop(self, node, ch):
        # clang doesn't expose the operator token directly; recover it from the
        # source between the two operands. clang member-ref/ternary extents can be
        # off, yielding a garbled token -- validate and fail loudly if so, so we
        # never emit `a  b` (missing operator) as silently-wrong Python.
        left_end = ch[0].extent.end.offset
        right_start = ch[1].extent.start.offset
        tok = self.src[left_end:right_start].decode("utf-8", "replace").strip()
        tok = {"&&": "and", "||": "or"}.get(tok, tok)
        if tok not in self.ALLOWED_BINOPS:
            raise Unsupported("operator %r" % tok)
        return tok

    def _unary_op(self, node):
        """The leading prefix operator of a UNARY_OPERATOR (``&``/``*``/``!``/``-``/
        ``++``/``--``), recovered from the node's own source text. Empty for a
        postfix operator (text starts with the operand)."""
        m = re.match(r"\s*(\+\+|--|[&*!~+-])", self.text(node))
        return m.group(1) if m else ""

    def _unop(self, node):
        ch = list(node.get_children())
        if not ch:
            raise Unsupported("unary")
        operand = ch[0]
        pfx = self._unary_op(node)
        if pfx == "!":
            return "not %s" % self.expr(operand)
        if pfx == "-":
            return "-%s" % self.expr(operand)
        if pfx == "~":
            return "~%s" % self.expr(operand)
        if pfx == "&":
            inner = self._unwrap(operand)
            # &boxed_static -> its box (a 1-element list)
            if (
                inner.kind == CursorKind.DECL_REF_EXPR
                and pyname(inner.spelling) in self.static_live
            ):
                return '_st["%s"]' % pyname(inner.spelling)
            # &arr[i] -> the element in string form (e.g. nk_button_text wants a
            # 1-char string; the ord() char-value form is for arithmetic).
            if inner.kind == CursorKind.ARRAY_SUBSCRIPT_EXPR:
                ac = list(inner.get_children())
                return "%s[%s]" % (self.expr(ac[0]), self.expr(ac[1]))
            raise Unsupported("pointer op '&'")
        if pfx == "*":
            # dereference a pointer (a box in our model) -> its [0]
            return "%s[0]" % self.expr(operand)
        if pfx in ("++", "--"):
            raise Unsupported("in/decrement")
        return self.expr(operand)

    def call(self, node):
        ch = list(node.get_children())
        return self._call_from(ch[0], ch[1:])

    def _callee_name(self, node):
        """Resolve the function name from a callee node (descending through any
        UNEXPOSED/PAREN wrappers to the DECL_REF)."""
        if node.kind == CursorKind.DECL_REF_EXPR:
            return node.spelling
        if node.spelling:
            return node.spelling
        for c in node.get_children():
            nm = self._callee_name(c)
            if nm:
                return nm
        return ""

    def _render_args(self, args):
        rendered = [self.expr(a) for a in args]
        # An empty rendering means a macro-mangled / unexposed arg slipped
        # through (e.g. the nk_tree_push macro expansion). Fail loudly rather
        # than emit `foo(a, , b)`.
        if any(not r.strip() for r in rendered):
            raise Unsupported("empty arg (macro?)")
        return ", ".join(rendered)

    def _call_from(self, callee, args):
        name = self._callee_name(callee)
        if name == "nk_labelf":
            # nk_labelf(ctx, align, fmt, args...) is printf-style; pyNuklear's
            # labelf takes (align, text), so format in Python.
            rest = args[1:] if args and self._is_ctx(args[0]) else args
            if len(rest) >= 2:
                align, fmt = self.expr(rest[0]), self.expr(rest[1])
                fa = [self.expr(a) for a in rest[2:]]
                # Only apply Python `%` when the conversion-specifier count matches
                # the arg count -- C printf ignores surplus args (some demos pass a
                # value with a spec-less format), and a mismatch would raise.
                nspec = len(re.findall(r"%[-+ #0-9.*]*[diouxXeEfFgGcs]", fmt))
                if fa and nspec == len(fa):
                    return "nuklear.labelf(%s, %s %% (%s,))" % (
                        align,
                        fmt,
                        ", ".join(fa),
                    )
                return "nuklear.labelf(%s, %s)" % (align, fmt)
            raise Unsupported("labelf arity")
        if name == "nk_combo":
            # C: nk_combo(ctx, items, count, selected, item_height, size)
            # py: nuklear.combo(items, selected, item_height, size) -- the wrapper
            # derives count from the Python list, so drop the count arg.
            rest = args[1:] if args and self._is_ctx(args[0]) else args
            if len(rest) >= 5:
                keep = [rest[0]] + rest[
                    2:
                ]  # items, selected, item_height, size
                return "nuklear.combo(%s)" % self._render_args(keep)
            raise Unsupported("combo arity")
        if name == "nk_layout_row":
            # C: nk_layout_row(ctx, fmt, height, cols, ratios)
            # py: nuklear.layout_row(fmt, height, ratios) -- count from the list.
            rest = args[1:] if args and self._is_ctx(args[0]) else args
            if len(rest) >= 4:
                keep = [rest[0], rest[1], rest[3]]  # fmt, height, ratios
                return "nuklear.layout_row(%s)" % self._render_args(keep)
            raise Unsupported("layout_row arity")
        if name in STRUCT_CTORS:
            rendered = self._render_args(args)
            if name == "nk_rgb":  # nk_rgb(r,g,b) -> Color(r,g,b, 255)
                return "nk.Color(%s, 255)" % rendered
            return "%s(%s)" % (STRUCT_CTORS[name], rendered)
        if name.startswith("nk_"):
            if self.bound and name not in self.bound:
                raise Unsupported("unbound %s" % name)
            # drop the leading ctx arg, map nk_foo -> nuklear.foo
            rest = args[1:] if args and self._is_ctx(args[0]) else args
            return "nuklear.%s(%s)" % (name[3:], self._render_args(rest))
        if name in LIBC:
            return "%s(%s)" % (LIBC[name], self._render_args(args))
        raise Unsupported("call " + (name or "?"))

    def _is_ctx(self, node):
        t = node.type
        return "nk_context" in t.spelling

    _INT_KINDS = frozenset(
        [
            TypeKind.INT,
            TypeKind.UINT,
            TypeKind.SHORT,
            TypeKind.USHORT,
            TypeKind.LONG,
            TypeKind.ULONG,
            TypeKind.LONGLONG,
            TypeKind.ULONGLONG,
            TypeKind.CHAR_S,
            TypeKind.SCHAR,
            TypeKind.UCHAR,
            TypeKind.BOOL,
        ]
    )

    def _is_int_type(self, t):
        return t.get_canonical().kind in self._INT_KINDS

    def _narrow(self, outer, inner, rendered):
        """Honor C's implicit float->int narrowing at a conversion node: C
        silently truncates a `100.0f` passed to an `int` param, but nanobind
        rejects a Python float where an int is required. (int->float is fine.)"""
        if self._is_int_type(
            outer.type
        ) and inner.type.get_canonical().kind in (
            TypeKind.FLOAT,
            TypeKind.DOUBLE,
        ):
            return "int(%s)" % rendered
        return rendered

    def _is_char_type(self, t):
        return t.get_canonical().kind in (
            TypeKind.CHAR_S,
            TypeKind.SCHAR,
            TypeKind.UCHAR,
        )

    def _is_box(self, node):
        """True if `node` renders to a box/pointer (an `&x` or a pointer static)."""
        n = self._unwrap(node)
        if n.kind == CursorKind.UNARY_OPERATOR and self._unary_op(n) == "&":
            return True
        if n.kind == CursorKind.DECL_REF_EXPR:
            sk = self._static_key(n)
            if sk is not None and self.statics.get(sk) == "pointer":
                return True
        return False

    # -- out-parameter widgets ----------------------------------------------
    def _unwrap(self, node):
        """Descend through single-child UNEXPOSED/PAREN wrappers."""
        n = node
        while n.kind in (CursorKind.UNEXPOSED_EXPR, CursorKind.PAREN_EXPR):
            ch = list(n.get_children())
            if len(ch) != 1:
                break
            n = ch[0]
        return n

    def _as_call(self, node):
        """If node is a call (CALL_EXPR or multi-child UNEXPOSED_EXPR), return
        (name, arg_nodes); else None."""
        n = self._unwrap(node)
        if n.kind == CursorKind.CALL_EXPR:
            ch = list(n.get_children())
            return (self._callee_name(ch[0]), ch[1:]) if ch else None
        if n.kind == CursorKind.UNEXPOSED_EXPR:
            ch = list(n.get_children())
            if len(ch) >= 2 and self._callee_name(ch[0]):
                return (self._callee_name(ch[0]), ch[1:])
        return None

    def _deref_amp(self, node):
        """For an `&lvalue` arg, return the lvalue's Python text; else None."""
        n = self._unwrap(node)
        if n.kind == CursorKind.UNARY_OPERATOR and self._unary_op(n) == "&":
            ch = list(n.get_children())
            try:
                return self.expr(ch[0])
            except Unsupported:
                return None
        return None

    def _op_token(self, ch):
        le, rs = ch[0].extent.end.offset, ch[1].extent.start.offset
        return self.src[le:rs].decode("utf-8", "replace").strip()

    def _special_stmt(self, indent, node):
        """Handle statements that don't map 1:1: snprintf-into-buffer, the
        buffer null-terminate, and the buffer-based edit_string. Returns True if
        it emitted something."""
        n = self._unwrap(node)
        if n.kind == CursorKind.BINARY_OPERATOR:
            ch = list(n.get_children())
            if len(ch) == 2 and self._op_token(ch) == "=":
                rc = self._as_call(ch[1])
                # X = snprintf(buf, size, fmt, args...) -> buf = fmt % args; X = len(buf)
                if rc and rc[0] == "snprintf" and len(rc[1]) >= 3:
                    buf = self.expr(rc[1][0])
                    self.emit(
                        indent,
                        "%s = %s"
                        % (buf, self._sprintf_rhs(rc[1][2], rc[1][3:])),
                    )
                    self.emit(indent, "%s = len(%s)" % (self.expr(ch[0]), buf))
                    return True
                # buf[i] = 0  (C null-terminate on a char buffer) -> no-op
                lc = self._unwrap(ch[0])
                if lc.kind == CursorKind.ARRAY_SUBSCRIPT_EXPR:
                    base = self._unwrap(list(lc.get_children())[0])
                    if (
                        base.kind == CursorKind.DECL_REF_EXPR
                        and pyname(base.spelling) in self.char_buffers
                    ):
                        return True
        # sprintf(buf, fmt, args...) -> buf = fmt % (args,)  (combo/label headers)
        call = self._as_call(node)
        if call and call[0] == "sprintf" and len(call[1]) >= 2:
            buf = self.expr(call[1][0])
            self.emit(
                indent,
                "%s = %s" % (buf, self._sprintf_rhs(call[1][1], call[1][2:])),
            )
            return True
        # nk_edit_string(ctx, flags, buf, &len, max, filter) -> (ev, buf) = ...
        if call and call[0] == "nk_edit_string":
            a = call[1]
            rest = a[1:] if a and self._is_ctx(a[0]) else a
            if len(rest) >= 5:
                flags, buf = self.expr(rest[0]), self.expr(rest[1])
                mx, filt = self.expr(rest[3]), self.expr(rest[4])
                self.emit(
                    indent,
                    "(_ev, %s) = nuklear.edit_string(%s, %s, len(%s), %s, %s)"
                    % (buf, flags, buf, buf, mx, filt),
                )
                return True
        return False

    # C printf length modifiers (%lu, %zu, %lld, …) that Python's `%` rejects;
    # `i`/`u` conversions have no Python equivalent -> map to `d`.
    _CFMT = re.compile(r"%([-+ #0-9.*]*)(?:hh|ll|[lhLzjt])*([diouxXeEfFgGcs%])")

    def _norm_c_format(self, fmt_src):
        """Normalise a rendered C format-string literal to Python `%` form."""
        return self._CFMT.sub(
            lambda m: (
                "%" + m.group(1) + ("d" if m.group(2) in "iu" else m.group(2))
            ),
            fmt_src,
        )

    def _sprintf_rhs(self, fmt_node, arg_nodes):
        """RHS for `buf = fmt % (args,)` from a (s)(n)printf's fmt + arg nodes."""
        fmt = self._norm_c_format(self.expr(fmt_node))
        fa = [self.expr(a) for a in arg_nodes]
        return "%s %% (%s,)" % (fmt, ", ".join(fa)) if fa else fmt

    def _try_outparam(self, name, args):
        """Return (target, call_expr) for an out-param widget, or None."""
        spec = OUTPARAM.get(name)
        if not spec or spec["out"] >= len(args):
            return None
        lval = self._deref_amp(args[spec["out"]])
        if lval is None:
            return None
        py_args = []
        for i, a in enumerate(args):
            if i == 0 and self._is_ctx(a):
                continue
            py_args.append(lval if i == spec["out"] else self.expr(a))
        call = "nuklear.%s(%s)" % (spec["method"], ", ".join(py_args))
        target = "(_changed, %s)" % lval if spec["ret"] == "tuple" else lval
        return target, call

    # -- statement rendering --
    def _has_parse_error(self, node):
        if not self.error_offsets:
            return False
        s, e = node.extent.start.offset, node.extent.end.offset
        return any(s <= off <= e for off in self.error_offsets)

    def stmt(self, indent, node):
        self.stmts += 1
        k = node.kind
        # A leaf statement overlapping a parse error (unknown symbol from a
        # version-skewed example) is untrustworthy -- clang drops/mangles its
        # AST. Flag it. (Compound/if/for/while recurse so only the bad leaf goes.)
        if k not in (
            CursorKind.COMPOUND_STMT,
            CursorKind.IF_STMT,
            CursorKind.FOR_STMT,
            CursorKind.WHILE_STMT,
        ) and self._has_parse_error(node):
            self.unsup(indent, node, "unknown symbol / parse error")
            return
        try:
            if k == CursorKind.COMPOUND_STMT:
                self.block(indent, node)
                return
            if k == CursorKind.DECL_STMT:
                self.decl_stmt(indent, node)
                return
            if k == CursorKind.IF_STMT:
                self.if_stmt(indent, node)
                return
            if k == CursorKind.FOR_STMT:
                self.for_stmt(indent, node)
                return
            if k == CursorKind.WHILE_STMT:
                ch = list(node.get_children())
                self.emit(indent, "while %s:" % self.expr(ch[0]))
                self.body(indent, ch[1])
                return
            if k == CursorKind.CONTINUE_STMT:
                self.emit(indent, "continue")
                return
            if k == CursorKind.BREAK_STMT:
                self.emit(indent, "break")
                return
            if k == CursorKind.RETURN_STMT:
                ch = list(node.get_children())
                self.emit(indent, "return " + (self.expr(ch[0]) if ch else ""))
                return
            if k in (
                CursorKind.CALL_EXPR,
                CursorKind.BINARY_OPERATOR,
                CursorKind.UNARY_OPERATOR,
                CursorKind.COMPOUND_ASSIGNMENT_OPERATOR,
                CursorKind.UNEXPOSED_EXPR,
                CursorKind.PAREN_EXPR,
            ):
                if self._special_stmt(indent, node):
                    return
                call = self._as_call(node)
                if call and call[0] in OUTPARAM:
                    op = self._try_outparam(*call)
                    if op:
                        self.emit(indent, "%s = %s" % op)
                        return
                self.emit(indent, self.expr(node))
                return
            raise Unsupported(str(k))
        except Unsupported as e:
            self.unsup(indent, node, str(e))

    def block(self, indent, node):
        kids = list(node.get_children())
        if not kids:
            self.emit(indent, "pass")
            return
        for c in kids:
            self.stmt(indent, c)

    def body(self, indent, node):
        """Render a statement as an indented block under the current line,
        guaranteeing a non-empty (valid Python) block -- if everything in it was
        unsupported (comments only), append a `pass`."""
        start = len(self.out)
        if node.kind == CursorKind.COMPOUND_STMT:
            for c in node.get_children():
                self.stmt(indent + 1, c)
        else:
            self.stmt(indent + 1, node)
        if not any(
            self.out[i].strip() and not self.out[i].strip().startswith("#")
            for i in range(start, len(self.out))
        ):
            self.emit(indent + 1, "pass")

    def decl_stmt(self, indent, node):
        for v in node.get_children():
            if v.kind != CursorKind.VAR_DECL:
                self.unsup(indent, v, "non-var decl")
                continue
            if v.storage_class == StorageClass.STATIC:
                continue  # handled once in the persistent _st init block
            nm = pyname(v.spelling)
            # pointers / structs -> unsupported (no Python equivalent without box
            # analysis / struct modelling). Record the name so later uses flag too.
            if v.type.kind == TypeKind.POINTER:
                self.unsup(indent, v, "pointer local")
                self.undefined.add(nm)
                continue
            if v.type.get_canonical().kind == TypeKind.RECORD:
                self.unsup(indent, v, "struct local")
                self.undefined.add(nm)
                continue
            init = [c for c in v.get_children() if c.kind.is_expression()]
            # arrays, keyed by element type: a `char[]` is a string buffer (str);
            # a scalar/string array (`int a[5]`, `const char *names[]`, `float
            # r[]`) is a Python list; anything else is unsupported.
            if v.type.kind in (
                TypeKind.CONSTANTARRAY,
                TypeKind.INCOMPLETEARRAY,
                TypeKind.VARIABLEARRAY,
            ):
                elem = v.type.get_array_element_type()
                strlit = self._array_init_node(v)
                if self._is_char_type(elem):
                    if (
                        strlit is not None
                        and strlit.kind == CursorKind.STRING_LITERAL
                    ):
                        self.emit(indent, "%s = %s" % (nm, self.expr(strlit)))
                    else:  # a char buffer (snprintf/edit_string target) -> str
                        self.emit(indent, '%s = ""' % nm)
                        self.char_buffers.add(nm)
                elif self._is_scalar_or_str(elem):
                    try:
                        self.emit(indent, "%s = %s" % (nm, self._list_init(v)))
                    except Unsupported as e:
                        self.unsup(indent, v, str(e))
                        self.undefined.add(nm)
                else:
                    self.unsup(indent, v, "array local")
                    self.undefined.add(nm)
                continue
            if init:
                try:
                    self.emit(indent, "%s = %s" % (nm, self.expr(init[-1])))
                except Unsupported as e:
                    self.unsup(indent, v, str(e))
                    self.undefined.add(nm)
            else:
                # default-initialize by type
                default = (
                    "0.0"
                    if v.type.kind in (TypeKind.FLOAT, TypeKind.DOUBLE)
                    else "0"
                )
                self.emit(indent, "%s = %s" % (nm, default))

    def if_stmt(self, indent, node):
        ch = list(node.get_children())
        cond, then = ch[0], ch[1]
        # An out-param widget used as a condition (`if (nk_slider_int(...,&v,...))`)
        # is hoisted: do the call, assign the new value, branch on the change flag.
        call = self._as_call(cond)
        if call and call[0] in OUTPARAM:
            op = self._try_outparam(*call)
            if op:
                target, callexpr = op
                self.emit(indent, "%s = %s" % (target, callexpr))
                self.emit(
                    indent,
                    "if %s:"
                    % ("_changed" if target.startswith("(") else target),
                )
                self.body(indent, then)
                if len(ch) > 2:
                    self.emit(indent, "else:")
                    self.body(indent, ch[2])
                return
        # A pointer/unsupported condition flags the whole if (fail loudly) rather
        # than emitting a half-translated branch.
        condpy = self.expr(cond)
        self.emit(indent, "if %s:" % condpy)
        self.body(indent, then)
        if len(ch) > 2:
            # Render `else if` as a nested `else:`/`if` (semantically identical to
            # elif, and robust: each level is handled independently and gets its
            # own pass-guard / unsupported marker via body()).
            self.emit(indent, "else:")
            self.body(indent, ch[2])

    def for_stmt(self, indent, node):
        # Recognize the canonical `for (i = A; i < B; ++i)` integer loop and turn
        # it into `for i in range(A, B):`. Anything else is unsupported.
        ch = list(node.get_children())
        try:
            if len(ch) == 4:
                init, cond, inc, body = ch
                var, lo = self._for_init(init)
                hi = self._for_cond(cond, var)
                self._for_inc_ok(inc, var)
                self.emit(indent, "for %s in range(%s, %s):" % (var, lo, hi))
                self.body(indent, body)
                return
        except Unsupported:
            pass
        self.unsup(indent, node, "for-loop shape")

    def _for_init(self, node):
        # i = A   (BINARY_OPERATOR '=') or  int i = A (DECL_STMT)
        if node.kind == CursorKind.DECL_STMT:
            v = list(node.get_children())[0]
            init = [c for c in v.get_children() if c.kind.is_expression()]
            return pyname(v.spelling), self.expr(init[-1]) if init else "0"
        if node.kind in (CursorKind.BINARY_OPERATOR,):
            a, b = list(node.get_children())
            return self.expr(a), self.expr(b)
        raise Unsupported("for-init")

    def _for_cond(self, node, var):
        ch = list(node.get_children())
        if node.kind == CursorKind.BINARY_OPERATOR and len(ch) == 2:
            op = self._binop(node, ch)
            if op == "<":
                return self.expr(ch[1])
            if op == "<=":
                return "%s + 1" % self.expr(ch[1])
        raise Unsupported("for-cond")

    def _for_inc_ok(self, node, var):
        txt = self.text(node).strip()
        if txt in ("++%s" % var, "%s++" % var):
            return
        raise Unsupported("for-inc")

    def run(self, func_cursor):
        self.func_name = func_cursor.spelling
        # Non-ctx parameters become Python params (with `=0` defaults so the
        # simple demo runner can still call `fn(nuklear)`).
        self.params = []
        for i, a in enumerate(func_cursor.get_arguments()):
            if i == 0 and self._is_ctx(a):
                continue
            self.params.append(pyname(a.spelling or ("arg%d" % i)))
        body = None
        for c in func_cursor.get_children():
            if c.kind == CursorKind.COMPOUND_STMT:
                body = c
        if body is None:
            raise SystemExit("function has no body")
        self._analyze_statics(body)
        if self.statics:
            self._emit_static_init(1)
        self.block(1, body)

    # -- static-local persistence + box analysis ----------------------------
    def _analyze_statics(self, body):
        for c in body.walk_preorder():
            if (
                c.kind == CursorKind.VAR_DECL
                and c.storage_class == StorageClass.STATIC
            ):
                t = c.type
                init = [x for x in c.get_children() if x.kind.is_expression()]
                if t.kind == TypeKind.POINTER:
                    kind = "pointer"
                elif t.kind in (
                    TypeKind.CONSTANTARRAY,
                    TypeKind.INCOMPLETEARRAY,
                    TypeKind.VARIABLEARRAY,
                ):
                    # NB: for `int a[5]` the size literal `5` is itself a child
                    # expression, so we can't just take the last expr -- find the
                    # real initializer (an init-list or string) explicitly.
                    u = self._array_init_node(c)
                    if u is not None and u.kind == CursorKind.STRING_LITERAL:
                        kind = "array"  # char buffer from a string literal
                    elif self._is_scalar_or_str(t.element_type):
                        # `{a,b,c}` (or no init -> zero-filled) over scalars/strings
                        # -> a Python list. A non-scalar element type is out of scope.
                        kind = "list"
                    else:
                        kind = "bad"
                elif t.get_canonical().kind == TypeKind.RECORD:
                    # `static struct nk_color c = {…}` -> a persisted instance,
                    # if we know the Python type and it has a brace initializer.
                    tag = t.get_declaration().spelling
                    kind = (
                        "struct"
                        if tag in STRUCT_TYPE_MAP
                        and init
                        and self._unwrap(init[-1]).kind
                        == CursorKind.INIT_LIST_EXPR
                        else "bad"
                    )
                else:
                    kind = "scalar"
                base = pyname(c.spelling)
                key = base
                n = 2
                while key in self.statics:  # disambiguate sibling-scope reuse
                    key, n = "%s_%d" % (base, n), n + 1
                self.statics[key] = kind
                self.static_decls[key] = c
                self.static_key_by_usr[c.get_usr()] = key
                self.static_key_by_name[base] = key

    def _array_init_node(self, decl):
        """The initializer of an array VAR_DECL (an INIT_LIST_EXPR or STRING_
        LITERAL child), skipping the array-size literal; None if uninitialised."""
        for x in decl.get_children():
            u = self._unwrap(x)
            if u.kind in (CursorKind.INIT_LIST_EXPR, CursorKind.STRING_LITERAL):
                return u
        return None

    def _is_scalar_or_str(self, t):
        """An array element type we can hold in a Python list: a number, a char,
        or a `const char *` (string)."""
        ck = t.get_canonical().kind
        if ck == TypeKind.POINTER:
            return self._is_char_type(t.get_pointee())
        return ck in self._INT_KINDS or ck in (TypeKind.FLOAT, TypeKind.DOUBLE)

    def _array_len(self, t):
        """Declared element count for a CONSTANTARRAY, else None."""
        return t.get_array_size() if t.kind == TypeKind.CONSTANTARRAY else None

    def _emit_static_init(self, indent):
        self.emit(indent, "_st = %s.__dict__" % self.func_name)
        self.emit(indent, 'if "_init" not in _st:')
        self.emit(indent + 1, '_st["_init"] = 1')
        # non-pointers first (a pointer init like `&a` references a's box).
        order = [n for n in self.static_decls if self.statics[n] != "pointer"]
        order += [n for n in self.static_decls if self.statics[n] == "pointer"]
        for n in order:
            kind = self.statics[n]
            if kind == "bad":
                continue  # not modelled; _static_ref flags any use
            v = self.static_decls[n]
            init = [x for x in v.get_children() if x.kind.is_expression()]
            try:
                if kind == "scalar":
                    if init:
                        val = self.expr(init[-1])
                    else:
                        val = (
                            "0.0"
                            if v.type.kind in (TypeKind.FLOAT, TypeKind.DOUBLE)
                            else "0"
                        )
                    line = '_st["%s"] = [%s]' % (n, val)
                elif kind == "array":
                    line = '_st["%s"] = %s' % (
                        n,
                        self.expr(self._array_init_node(v)),
                    )
                elif kind == "list":
                    line = '_st["%s"] = %s' % (n, self._list_init(v))
                elif kind == "struct":
                    ctor = STRUCT_TYPE_MAP[v.type.get_declaration().spelling]
                    il = self._unwrap(init[-1])
                    fields = [self.expr(e) for e in il.get_children()]
                    line = '_st["%s"] = %s(%s)' % (n, ctor, ", ".join(fields))
                else:  # pointer
                    line = '_st["%s"] = %s' % (
                        n,
                        self.expr(init[-1]) if init else "None",
                    )
                self.emit(indent + 1, line)
                self.static_live.add(n)
            except Unsupported:
                pass  # left out of _st -> _static_ref flags any use

    def _list_init(self, decl):
        """Python-list literal for a `static T a[N] = {…}` (or uninitialised)
        array of scalars/strings, zero-padded to the declared length."""
        t = decl.type
        default = (
            "0.0"
            if t.element_type.get_canonical().kind
            in (TypeKind.FLOAT, TypeKind.DOUBLE)
            else (
                '""'
                if t.element_type.get_canonical().kind == TypeKind.POINTER
                else "0"
            )
        )
        il = self._array_init_node(decl)
        elems = [self.expr(e) for e in il.get_children()] if il else []
        n = self._array_len(t) or len(elems)
        elems += [default] * (n - len(elems))
        return "[%s]" % ", ".join(elems)

    def _static_ref(self, name):
        """Value-read form of a static: scalars are boxed lists (deref [0]);
        arrays/lists/structs are the object itself (`_st[name]`)."""
        if name not in self.static_live:
            raise Unsupported("static %s not modelled" % name)
        return (
            '_st["%s"][0]' if self.statics[name] == "scalar" else '_st["%s"]'
        ) % name

    def _static_key(self, node):
        """Resolve a DECL_REF node to its scope-unique static pykey, or None."""
        ref = getattr(node, "referenced", None)
        if ref is not None:
            return self.static_key_by_usr.get(ref.get_usr())
        return None


def _clang_builtin_include():
    """Path to clang's builtin header dir (stddef.h/stdarg.h live here)."""
    import glob
    import subprocess

    try:
        rd = (
            subprocess.check_output(
                ["clang", "-print-resource-dir"], stderr=subprocess.DEVNULL
            )
            .decode()
            .strip()
        )
        inc = os.path.join(rd, "include")
        if os.path.exists(os.path.join(inc, "stddef.h")):
            return inc
    except Exception:
        pass
    cands = sorted(glob.glob("/usr/lib*/clang/*/include"), reverse=True)
    for c in cands:
        if os.path.exists(os.path.join(c, "stddef.h")):
            return c
    return None


def build_const_map():
    """NK_FOO -> 'nk.<Class>.<MEMBER>.value' when pyNuklear exposes it, else the
    integer value with a trailing comment. Built by introspecting the installed
    package, so it only ever emits names that actually exist."""
    import enum

    cmap = {}
    try:
        import pynuklear as nk
    except Exception:
        return cmap
    for cls_name in dir(nk):
        cls = getattr(nk, cls_name)
        if isinstance(cls, type) and issubclass(cls, enum.Enum):
            for member in cls:
                # member.name like WINDOW_BORDER -> NK_WINDOW_BORDER
                cmap.setdefault(
                    "NK_" + member.name, "nk.%s.%s" % (cls_name, member.name)
                )
    return cmap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("function")
    ap.add_argument("-o", "--output")
    args = ap.parse_args()

    try:
        ci.Index.create()
    except ci.LibclangError:
        for cand in ("/usr/lib64/libclang.so", "/usr/lib/libclang.so"):
            if os.path.exists(cand):
                ci.Config.set_library_file(cand)
                break

    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    nkdir = os.path.join(root, "contrib", "nuklear")
    defs = [
        "NK_INCLUDE_FIXED_TYPES",
        "NK_INCLUDE_STANDARD_IO",
        "NK_INCLUDE_STANDARD_VARARGS",
        "NK_INCLUDE_DEFAULT_ALLOCATOR",
        "NK_INCLUDE_VERTEX_BUFFER_OUTPUT",
        "NK_INCLUDE_FONT_BAKING",
        "NK_INCLUDE_DEFAULT_FONT",
    ]
    # The demo .c files are NOT standalone translation units -- in the real
    # build they're textually #included after the system headers and nuklear.h
    # (see main.c). Parsed alone, snprintf/atof/size_t/nk_* are all undeclared
    # and clang's error recovery silently DROPS whole statements (the flags arg,
    # the for-loop, ...). So we parse a synthetic wrapper TU that reproduces that
    # context and #includes the demo file -- giving a complete, correct AST.
    src_abs = os.path.abspath(args.source)
    wrapper = "".join("#define %s\n" % d for d in defs)
    wrapper += (
        "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n"
        "#include <math.h>\n#include <stdarg.h>\n#include <limits.h>\n"
        "#include <time.h>\n#include <assert.h>\n"
    )
    wrapper += '#include "%s"\n' % os.path.join(nkdir, "nuklear.h")
    # LEN/MIN/MAX are defined in the Nuklear demos' own main.c (which #includes
    # these files); reproduce them so their uses parse.
    wrapper += (
        "#define LEN(a) (sizeof(a)/sizeof((a)[0]))\n"
        "#define MIN(a,b) ((a) < (b) ? (a) : (b))\n"
        "#define MAX(a,b) ((a) > (b) ? (a) : (b))\n"
    )
    wrapper += '#include "%s"\n' % src_abs
    cargs = ["-I", nkdir]
    # libclang via cindex doesn't auto-add clang's builtin header dir (stddef.h,
    # stdarg.h, ...). Without it <stdio.h> can't find stddef.h, size_t is
    # undeclared, and statements using it (the for-loop counter!) get dropped.
    rdir = _clang_builtin_include()
    if rdir:
        cargs += ["-isystem", rdir]
    index = ci.Index.create()
    tu = index.parse(
        "__gen_demo_wrapper__.c",
        args=cargs,
        unsaved_files=[("__gen_demo_wrapper__.c", wrapper)],
        options=ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD,
    )
    with open(args.source, "rb") as f:
        src = f.read()

    func = None
    for c in tu.cursor.walk_preorder():
        if (
            c.kind == CursorKind.FUNCTION_DECL
            and c.spelling == args.function
            and c.is_definition()
        ):
            func = c
    if func is None:
        sys.exit("function %r not found in %s" % (args.function, args.source))

    t = Transpiler(tu, src, build_const_map())
    try:
        from pynuklear import _nuklearc

        t.bound = {
            n for n in dir(_nuklearc) if n.startswith(("nk_", "nkWrapper_"))
        }
    except Exception:
        t.bound = set()
    # Parse errors in the demo source itself (e.g. symbols from a newer upstream
    # example that the vendored nuklear.h lacks) -> flag the affected statements.
    t.error_offsets = [
        d.location.offset
        for d in tu.diagnostics
        if d.severity >= ci.Diagnostic.Error
        and d.location.file
        and os.path.abspath(d.location.file.name) == src_abs
    ]
    t.run(func)

    header = [
        "# GENERATED by tools/gen_demo.py from %s (function %r)."
        % (os.path.basename(args.source), args.function),
        "# Lines marked '# UNSUPPORTED' use C constructs outside the transpiler's",
        "# subset (pointers, buffers, switch, ...) and need a hand pass.",
        "import math",
        "import pynuklear as nk",
        "",
        "",
        "def %s(%s):"
        % (
            args.function,
            ", ".join(["nuklear"] + ["%s=0" % p for p in t.params]),
        ),
    ]
    text = "\n".join(header + t.out) + "\n"
    if args.output:
        with open(args.output, "w") as f:
            f.write(text)
    else:
        sys.stdout.write(text)

    total = t.stmts
    cov = 100.0 * (total - t.unsupported) / total if total else 0.0
    sys.stderr.write(
        "\n[gen_demo] %s::%s -> %d statements, %d unsupported "
        "(%.0f%% transliterated)\n"
        % (
            os.path.basename(args.source),
            args.function,
            total,
            t.unsupported,
            cov,
        )
    )


if __name__ == "__main__":
    main()
