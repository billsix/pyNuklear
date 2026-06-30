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
