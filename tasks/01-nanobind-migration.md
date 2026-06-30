# Migrate bindings from ctypes to nanobind

**Status:** proposed — not started (needs go-ahead before implementation)
**Created:** 2026-06-30
**Depends on:** nothing (this is the foundation; tasks 02–07 build on the binding style chosen here)
**Blocks:** 02, 03, 04, 05, 06, 07

## Goal

Replace pyNuklear's current binding mechanism — a hand-compiled C extension
(`pynuklearc`) that is loaded back at runtime via `ctypes.CDLL` and described
function-by-function with `arglist`/`restype` — with real
[nanobind](https://github.com/wjakob/nanobind) C++ bindings. The result should be
a proper compiled extension module that exposes Nuklear to Python with type
safety, less boilerplate, and no runtime `ctypes` indirection, while preserving
the existing Pythonic `NuklearContext` method-style API as closely as possible.

## Why this is first

Every later task depends on the binding style. The wheel/packaging work (02, 03),
cross-platform builds (04, 05), and the clang-based auto-generator (06, 07) should
all target nanobind, not ctypes. Doing nanobind last would mean redoing all of it.

## Current state (what we're replacing)

- `setup.py` compiles `contrib/nuklear/nuklearGLFWOpenGL3.c` into a C extension
  named `pynuklearc` (Nuklear is header-only; `NK_IMPLEMENTATION` + the GLFW/GL3
  backend are baked into that one `.so`, linked against `glfw`).
- `src/pynuklear/nuklear.py` then does `_nuklear = ctypes.CDLL(inspect.getfile(pynuklearc))`
  and declares each function's signature by hand (~1980 lines).
- Structs are mirrored as `ctypes.Structure` (`Color`, `Vec2`, `Rect`, …); Nuklear
  `#define` constants are Python `Enum`s; functions are attached as methods on
  `NuklearContext`.
- `contrib/nuklear/nuklearWrappers.h` holds `nkWrapper_*` C shims for things ctypes
  can't reach (nested struct fields, `nk_style_push_*`, text-width measurement).

## Plan

- [ ] Decide the build backend. Recommended: **scikit-build-core + CMake** (the
      standard nanobind setup), which also sets up tasks 02/03/05 well. Alternative:
      nanobind's setuptools helper. Record the decision in Notes.
- [ ] Add nanobind as a build dependency (submodule or PyPI `nanobind`), and a
      `CMakeLists.txt` that builds Nuklear + the GLFW/GL3 backend + the nanobind
      module into one extension.
- [ ] Write the C++ binding translation unit: `nb::class_` for the structs
      (`Color`, `ColorF`, `Vec2`, `Rect`, …), `nb::enum_` for the constant groups
      (`SymbolType`, `Keys`, `Buttons`, `TreeType`, `PanelFlags`, `AntiAliasing`, …),
      and function bindings for the Nuklear API.
- [ ] Port the `nkWrapper_*` shims from `nuklearWrappers.h` into the nanobind layer
      (nanobind can poke nested struct fields directly, so some shims may disappear).
- [ ] **Decide what happens to the `callerFrameInfo` widget-identity hack.** Today
      a Python wrapper walks 3 stack frames back and uses the caller's filename+line
      as the widget hash. nanobind code is C++ and can't do Python frame inspection
      cheaply. Likely answer: keep a **thin Python shim layer** over the nanobind
      module that does the frame inspection and passes the hash down, OR expose the
      `*_hashed` functions and require explicit ids. This is the trickiest design
      call — resolve it before bulk-porting functions.
- [ ] Keep the public API stable: `import pynuklear as nk`, `nk.NuklearContext`,
      `nuklear.begin(...)`, `nuklear.button_label(...)`, etc. should still work so the
      demo and `overview.py` don't need rewriting (much).
- [ ] Port the GLFW3 backend wrapper (`glfw3.py`) — especially `glfw3_render()`'s
      OpenGL-state save/restore — onto the new module.
- [ ] Get `demo()` running against the nanobind build as the acceptance test.
- [ ] Remove the dead ctypes path once parity is reached.

## Notes / decisions

- nanobind needs **C++17** and a C++ compiler; the current build is C-only. The
  container/CI tasks must install a C++ toolchain.
- nanobind requires Python ≥ 3.8 and links against a specific Python — this makes
  wheels Python-version-specific (relevant to tasks 03/05).
- Consider whether to keep supporting the OpenGL2 backend (`nuklearGLFWOpenGL2.c`)
  or drop it; the current build only compiles the GL3 one.

## Open questions

- Keep the source-location widget-ID magic, or move to explicit ids? (API-visible.)
- scikit-build-core/CMake vs nanobind's setuptools path — which fits the GA-style
  Makefile flow in task 02 best?
- Is a thin Python wrapper layer over the nanobind core acceptable, or do we want a
  pure-nanobind surface?
