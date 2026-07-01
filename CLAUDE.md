# CLAUDE.md — pyNuklear

Notes for working in this repo. pyNuklear is Python bindings to
[Nuklear](https://github.com/Immediate-Mode-UI/Nuklear), a single-header ANSI-C
immediate-mode GUI library. Written ~2017–2018, published to PyPI at **0.0.6**,
MIT licensed. **The project is deprecated** (README points users to pyimgui); the
last commits deprecate it. It was Linux-only in practice.

## The build & binding mechanism (the key thing to understand)

As of the nanobind migration (task 01), the bindings are a real compiled
nanobind extension, built by **scikit-build-core + CMake** (`pyproject.toml`,
`CMakeLists.txt`). Nuklear is header-only, and the build uses **two translation
units** so Nuklear's C source is never compiled by a C++ compiler:

1. `csrc/nuklear_impl.c` — compiled as **C**. `#define`s `NK_IMPLEMENTATION` +
   `NK_GLFW_GL3_IMPLEMENTATION` (+ the same `NK_INCLUDE_*` set the old build
   used) and includes `nuklear.h`, the gl3w loader, the GLFW/GL3 backend, and
   `nuklearWrappers.h`. This is the whole library + renderer in one object.
2. `csrc/nuklear_ext.cpp` — compiled as **C++**, the nanobind bindings. It only
   sees nuklear.h *declarations* (no `NK_IMPLEMENTATION`); the matching
   `NK_INCLUDE_*` defines keep struct layouts identical across the two TUs. It
   produces the module `pynuklear._nuklearc`.
3. `src/pynuklear/nuklear.py` is a thin Python shim over `_nuklearc`: it re-exports
   the struct types, keeps the 41 enums and the `NuklearContext` method layout, and
   keeps the source-location widget-id trick (`callerFrameInfo`). No more ctypes.

Gotcha worth knowing: Nuklear declares constructor *functions* named
`nk_vec2`/`nk_rect`/… that shadow the like-named struct tags, so in C++ the bare
names resolve to functions — the bindings alias the tags (`NkVec2 = struct
nk_vec2`, …) to use them as types.

**History:** earlier versions used a hand-written `ctypes` layer (`nuklear.py`
declaring every function's `arglist`/`restype`) over a `setup.py`-built
`Extension('pynuklearc', …)`. That path — `setup.py`, `MANIFEST.in`, and the old
`contrib/nuklear/nuklearGLFWOpenGL{2,3}.c` extension translation units — was
removed once the nanobind build's GUI demo was verified. Only GL3 is built; the
`nuklear_glfw_gl2.h` backend header is still vendored but unused.

## Binding generation (the bindings are mostly generated from nuklear.h)

The function bindings are **not** all hand-written. The split (tasks 06/07):

- **`tools/gen_bindings.py`** parses `contrib/nuklear/nuklear.h` with **libclang
  (`clang.cindex`)** and emits one `m.def(...)` per *auto-bindable* function into
  **`csrc/nuklear_ext_generated.inc`**, which `nuklear_ext.cpp` `#include`s inside
  `NB_MODULE`. "Auto-bindable" = every param/return is a scalar, `const char*`, a
  bound value struct, `nk_context*`, or an `enum nk_*` (passed from Python as an
  int and cast back at the call site). ~208 functions; ~232 total bound.
- **`csrc/nuklear_ext.cpp` is curated-only:** the value-struct `nb::class_`es, the
  GLFW/GL3 backend, the `nkWrapper_*` shims, and the **~11 complex functions** the
  generator can't express. Its name list MUST match `gen_bindings.py`'s
  `OVERRIDES` set so nothing is double-defined.

**The "hard cases" (`OVERRIDES`) — read this before swapping the generator (e.g.
to SWIG, pybind11, cffi, …).** Any binding approach has to handle these the same
way the curated C++ does, because they define the *Python API contract*:

- **Out-param widgets** return a tuple in Python, not via a C pointer:
  `nk_checkbox_label`/`nk_selectable_label`/`nk_slider_int`/`nk_slider_float`/
  `nk_progress`/`nk_property_int`/`nk_property_float`/`nk_tree_state_push` →
  `(changed, new_value)` (or just the value). (SWIG: `%apply int *OUTPUT` / typemaps.)
- **`nk_edit_string`** takes/returns a Python `str` (not a `char*` buffer), and its
  filter is an **integer id** (`filter_default`=0 …) resolved by `filter_table()`
  in C++ — we never round-trip a C function pointer through Python.
- **`nk_combo`** takes a Python `list[str]` (C wants `const char**`).
- **`nk_layout_row`** takes a Python `list[float]` (C wants `const float*` + count).
- **Widget-id hash:** `nk_tree_push`/`nk_tree_image_push` are C *macros* that bake
  in `__FILE__`/`__LINE__`. We expose the underlying `nk_tree_push_hashed` and the
  **Python** layer supplies the caller's filename+line via `callerFrameInfo()`
  (see `nuklear.py`). Any generator must preserve this — it's how Nuklear gives
  widgets stable identity, and it lives in Python on purpose.
- **GLFW window bridge:** pyglfw hands us a window *pointer*; `nk_glfw3_init` is
  bound to take its integer address (`uintptr_t`) and `reinterpret_cast`s it.
- **Struct-tag shadowing:** `nk_vec2`/`nk_rect`/… are also constructor *functions*
  in C, so C++ needs the `NkVec2 = struct nk_vec2` aliases (see above).
- **Enums + composed flags** (`EditTypes`, `PanelSet`, `TextAlign`, `WidgetStates`)
  are kept **hand-written in `nuklear.py`** — several are OR-combinations that don't
  map 1:1 to a C enum, so generating them is low-value / high-drift. A future
  generator could emit the straightforward C enums but should leave the composites.

**libclang gotchas that bit us (will bite any clang-based tool):**
- Parsing a demo/example `.c` *standalone* is wrong — they're meant to be
  `#include`d after the system headers + nuklear.h. Parse a **wrapper TU** that
  `#include`s those then the target file (see `gen_demo.py`).
- libclang via `cindex` does **not** auto-add clang's builtin header dir
  (`stddef.h`/`stdarg.h`); without `-isystem $(clang -print-resource-dir)/include`,
  `size_t` is undeclared and clang's error recovery **silently drops whole
  statements** (we lost an entire for-loop this way).
- `nk_byte*`/`unsigned char*` are not strings; non-const `char*` are output
  buffers (don't auto-bind); the `...fv` va_list siblings parse as implicit-int
  params named `va_list` (no `<stdarg.h>`). All are skipped.

**`tools/gen_demo.py`** is the companion transpiler (task 07): libclang →
Python demo from a Nuklear example C file. Handles the UI/control-flow subset
(incl. out-param widgets → tuple returns, the `nk_tree_push` macro, `if`/`for`/
`while`/`switch`-not-yet) and emits `# UNSUPPORTED` markers (never silently-wrong
Python) for the rest; ~89% on overview.c. Data-model notes worth knowing before
touching it (added when the combo dropdowns came up empty — the item widgets read
arrays/structs the transpiler was skipping):
- **`static` locals persist in the function's `__dict__`** (`_st`). Scalars are
  boxed as 1-element lists (so C `double *p = &a` can alias). **Scalar/string
  arrays → Python lists** (`_list_init`, zero-padded to declared length); **`static
  struct nk_color = {…}` → a persisted `nk.Color(…)` instance** (`STRUCT_TYPE_MAP`;
  fields are `def_rw`, so `c.r = …` works). Local (non-static) scalar/string arrays
  become plain Python lists too.
- **Static keys are scope-unique** (`selected`, `selected_2`, …) resolved per
  reference via the referenced decl's **USR** — overview.c reuses `static int
  selected[...]` in five sibling scopes with *different sizes*, so a name-keyed
  model would `IndexError`.
- **`nk_combo` / `nk_layout_row` drop the C count arg** (the Python wrappers derive
  it from the list). **C implicit float→int narrowing is honored** (`_narrow`:
  `100.0f` passed to an `int` param → `int(...)`, because nanobind won't coerce a
  Python float). **`sprintf`/`snprintf` → `buf = fmt % (...)`** with C format
  normalization (strip `%lu`/`%zu` length modifiers, `%i`/`%u`→`%d`).
- **Gotcha:** for `int a[5]` the array-size literal `5` is itself a child
  expression of the decl — the initializer is a *separate* INIT_LIST/STRING child
  (`_array_init_node`), so don't take "the last child expression" as the init.

The hand-port `src/pynuklear/demo/overview.py` is still there but the **generated**
demos live under `src/pynuklear/demo/generated/` (gitignored; `make gen-demos` /
`tools/gen_all_demos.sh` regenerate from the vendored `tools/gen_demo_samples/*.c`).
Run any with `python -m pynuklear.demo.run <name>` (host loop in
`src/pynuklear/demo/run.py`) or `make demo DEMO=<name>`.

**Current demo status (2026-07-01):** calculator **100%** (computes); overview
**89%** (runs, most sections functional); node_editor **34%** and set_style **4%**
(open but their core logic is skipped). **What still doesn't work in overview**
(the ~88 skipped statements, all documented in `tasks/08`): the **clock/calendar
combos** (`struct tm` — a libc record, not modelled), the **2D-char-array text
editor** (`char text[9][64]`), **complex `for`-loops** (multi-init/comma, the
chart-data-push and calendar-grid loops), **local structs** (`struct nk_rect
bounds`), `ctx->style.*` field writes, `switch`, and a few **unbound functions**.
Notably the **hover-tooltip widget is skipped** because
`nk_input_is_mouse_hovering_rect` takes a pointer-to-`nk_input` that
`gen_bindings.py` doesn't auto-bind (and `in = &ctx->input` is a pointer-local) —
this is *the* reason "hover doesn't show a tooltip"; hand-binding that predicate is
the top follow-up. Most of the rest are transpiler limits (structs / 2D arrays /
complex-for) independent of the header version, so task 09 (4.x) only lights up the
auto-bindable widgets, not these.

**Two API facts that the generated demos rely on (and that any future binding
approach should keep):**
- **Enums in `nuklear.py` are `IntEnum`** (not `Enum`): members are ints, so
  flag-`|` works and a bare member can be passed where the C wants an int; the
  methods' `.value` calls still work. The transpiler emits bare members
  (`nk.PanelFlags.WINDOW_BORDER`), not `.value`.
- **`NuklearContext.__getattr__` auto-exposes the whole binding surface**: any
  bound `nk_<name>` without an explicit hand-written wrapper is callable as
  `nuklear.<name>(*args)` → `_nuklearc.nk_<name>(self.ctx, *args)`. So you don't
  need a wrapper per function — only the ~72 with special handling (enums coerced,
  out-params → tuples) are written out; the rest fall through.

**Generated files are gitignored, regenerated at build time.** `nuklear_ext_generated.inc`
is produced by CMake (custom command running `gen_bindings.py`) when `python3-clang`
is present, and **shipped in the sdist** (`pyproject.toml` `sdist.include`) so users
without libclang can still build; if it's missing AND libclang is absent, CMake
errors clearly. So **libclang is effectively a build-time dependency now** (the
image installs `python3-clang`). `make generate` / `make check-generated` /
`make gen-demo SRC=… FUNC=…` drive these by hand.

## Code map

- `src/pynuklear/nuklear.py` — the Python surface. Re-exports the native struct
  types from `_nuklearc` (`Color`, `ColorF`, `Vec2`, `Rect`, …); Nuklear `#define`
  constants are pure-Python `Enum`s (`SymbolType`, `Keys`, `Buttons`, `TreeType`,
  `PanelFlags`, `AntiAliasing`, …). Functions are wrapped and attached as methods
  onto a `NuklearContext` class (`NuklearContext.tree_push = _tree_push`, etc.),
  giving an OO-ish `nuklear.button_label(...)` API. Calls into `_nuklearc` (no
  longer ctypes).
- `csrc/nuklear_ext.cpp` / `csrc/nuklear_impl.c` — the nanobind extension (see the
  build & binding mechanism above).
- `src/pynuklear/glfw3.py` (~170 ln) — GLFW + OpenGL3 backend glue. `glfw3_render()`
  is a hand-written wrapper that **saves and restores OpenGL state** (blend, scissor,
  etc.) around Nuklear's renderer, which otherwise clobbers it.
- `src/pynuklear/__init__.py` — just `from .nuklear import *`.
- `src/pynuklear/demo/overview.py` (~1020 ln) — Python port of Nuklear's
  `overview.c`; it has driven most of the binding coverage.
- `src/pynuklear/demo/glfw_opengl3/demo.py` — runnable demo (`demo()` function, no
  console-script entry point). Run with:
  `python -c "from pynuklear.demo.glfw_opengl3.demo import demo; demo()"`.
- `contrib/nuklear/` — vendored C. `nuklear.h` is **Nuklear 1.32.0**.
  `nuklearWrappers.h` holds small `nkWrapper_*` C shims for things ctypes can't do
  cleanly: poking nested struct fields (`ctx->style.window.header.align`), calling
  functions that take addresses of inner members (`nk_style_push_*`), text-width
  measurement.

## The widget-identity hack (`nuklear.py:41`, `callerFrameInfo`)

Nuklear is immediate-mode and needs a stable unique ID per widget. Instead of
making callers pass hash strings, `callerFrameInfo()` walks **three** stack frames
back (`f_back.f_back.f_back` — the chain is method → wrapper → caller) with
`inspect` and uses the caller's **filename + line number** as the widget hash. So
the source location *is* the widget identity. Consequence: widgets created from
the same source line (e.g. in a loop) collide; use the `*_id` variants
(`tree_push_id`, etc.) to disambiguate.

## Layout / conventions

This is an **older project that predates Bill's container-per-project template** —
there is no `Dockerfile`/`Makefile`/`entrypoint/` yet (task 02 adds them). Packaging
is `pyproject.toml` (scikit-build-core), and `tasks/` exists. Source lives under
`src/` (src-layout).

## Gotchas

- Don't confuse the vendored `contrib/nuklear/nuklear.h` (1.32.0) with the
  separately mounted upstream checkout at `/foo/opt/Nuklear/nuklear.h` next door —
  they're different copies and the upstream one may be newer.
- Building needs a C/C++ compiler + CMake + GLFW dev headers (`glfw-devel` on
  Fedora) + `python3-devel`; nanobind + scikit-build-core come in as build deps.
  The extension links `glfw` + `OpenGL::GL`.
- `requirements.txt` pins 2022-era runtime versions (`glfw`, `numpy`, `PyOpenGL`);
  pyMatrixStack was dropped — the demo's matrices use a numpy-only stack
  (`demo/glfw_opengl3/matrixstack.py`).
- `pyproject.toml` version (0.0.6) and the vendored Nuklear version (1.32.0) are
  the authoritative version facts — keep README in sync if they change.

## Unfinished work (from `TODO`)

Complete the constant enums; clean up VAO/VBO/shader on teardown; Windows build;
finish bindings to fully port `overview.c`, then `calculator.c`/`node_editor.c`/
`style.c`; protect OpenGL2 state the way the GL3 path does.
