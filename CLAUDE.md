# CLAUDE.md — pyNuklear

Notes for working in this repo. pyNuklear is Python bindings to
[Nuklear](https://github.com/Immediate-Mode-UI/Nuklear), a single-header ANSI-C
immediate-mode GUI library. Written ~2017–2018, published to PyPI at **0.0.6**,
MIT licensed. **The project is deprecated** (README points users to pyimgui); the
last commits deprecate it. It was Linux-only in practice.

## The build & binding mechanism (the key thing to understand)

Nuklear is header-only, so pyNuklear compiles it *into* a Python C extension
rather than linking a system library:

1. `setup.py` builds an `Extension('pynuklearc', sources=['contrib/nuklear/nuklearGLFWOpenGL3.c'], libraries=['glfw'])`.
   That `.c` translation unit `#define`s `NK_IMPLEMENTATION` and includes
   `nuklear.h` + the GLFW/GL3 backend, so the whole library + renderer end up in
   one `.so`.
2. `src/pynuklear/nuklear.py` then loads that very module back through ctypes:
   `_nuklear = ctypes.CDLL(inspect.getfile(pynuklearc))`. Every function gets its
   `arglist`/`restype` declared by hand.

So: **compile-time** Nuklear is a CPython extension; **runtime** it's reached via
`ctypes.CDLL` on that extension's file. Both `nuklearGLFWOpenGL2.c` and
`...GL3.c` exist as translation units, but `setup.py` only compiles the GL3 one.

## Code map

- `src/pynuklear/nuklear.py` (~1980 ln) — the heart. C structs mirrored as
  `ctypes.Structure` (`Color`, `ColorF`, `Vec2`, `Rect`, …); Nuklear `#define`
  constants become `Enum`s (`SymbolType`, `Keys`, `Buttons`, `TreeType`,
  `PanelFlags`, `AntiAliasing`, …). Functions are wrapped and attached as methods
  onto a `NuklearContext` class (`NuklearContext.tree_push = _tree_push`, etc.),
  giving an OO-ish `nuklear.button_label(...)` API over the flat C API.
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
there is no `Dockerfile`, `Makefile`, `entrypoint/`, or `tasks/`. It's a plain
`setup.py`/PyPI package. Source lives under `src/` (src-layout). Don't assume the
template scaffolding applies here.

## Gotchas

- Don't confuse the vendored `contrib/nuklear/nuklear.h` (1.32.0) with the
  separately mounted upstream checkout at `/foo/opt/Nuklear/nuklear.h` next door —
  they're different copies and the upstream one may be newer.
- Building needs a C compiler + GLFW dev headers (`glfw-devel` on Fedora) +
  `python3-devel`. The extension links `-lglfw`.
- Dependencies in `requirements.txt` are pinned to 2022-era versions (`glfw==2.5.3`,
  `numpy==1.23.1`, `pyMatrixStack==0.0.3`, `PyOpenGL==3.1.6`).
- `setup.py` version (0.0.6) and the vendored Nuklear version (1.32.0) are the
  authoritative version facts — keep README in sync if they change.

## Unfinished work (from `TODO`)

Complete the constant enums; clean up VAO/VBO/shader on teardown; Windows build;
finish bindings to fully port `overview.c`, then `calculator.c`/`node_editor.c`/
`style.c`; protect OpenGL2 state the way the GL3 path does.
