# Migrate bindings from ctypes to nanobind

**Status:** complete
**Completed:** 2026-06-30

migration complete; compiles, imports, smoke-tested, and the full
GUI demo runs end-to-end (verified headless via Xvfb + Mesa llvmpipe). Legacy
ctypes/setup.py path removed. (Archive once tasks 02–07 are also moving.)
**Created:** 2026-06-30
**Depends on:** nothing (this is the foundation; tasks 02–07 build on the binding style chosen here)
**Blocks:** 02, 03, 04, 05, 06, 07

## Decisions made (2026-06-30)

- **Build backend:** scikit-build-core + CMake + nanobind (see `pyproject.toml`,
  `CMakeLists.txt`). This sets up tasks 02/03/05 well.
- **Two translation units:** `csrc/nuklear_impl.c` compiles Nuklear + gl3w + the
  GLFW/GL3 backend as **C** (same NK_INCLUDE_* config as the old build);
  `csrc/nuklear_ext.cpp` holds the nanobind bindings as **C++** and only sees
  nuklear.h *declarations*. This avoids compiling Nuklear's C implementation
  under a C++ compiler. Module name: `pynuklear._nuklearc`.
- **Widget-id hash:** kept in Python (`callerFrameInfo` in `nuklear.py`) — the
  C++ layer exposes `nk_tree_push_hashed`/`nk_tree_state_push` and the Python
  shim supplies the caller's filename+line. API unchanged.
- **Enums stay pure-Python**; functions taking `enum nk_*` are wrapped in C++
  lambdas taking `int`, so the Python layer keeps passing `SomeEnum.value`.
- **edit_string / text filters:** filters are now integer ids (`filter_default`
  = 0, …) resolved in C++ (`filter_table`) instead of round-tripping a C
  function pointer; `edit_string` takes/returns a Python `str`. **This is a small
  API change** to the historical buffer-based signature — `demo/overview.py`'s
  edit_string call sites will need a minor adaptation (left for the GUI-verify
  step / task 07's regeneration).

## Build & verify (this environment)

```
pip install . --no-build-isolation --no-deps   # compiles the nanobind extension
```
Headless smoke test passed: module imports; `Rect/Vec2/Color/ColorF` construct and
round-trip; enums have correct values; 72 `NuklearContext` methods present; 128
native functions bound; `nk_rgb_cf(ColorF(1,0,0,1))` → `Color(255,0,0,255)` (a real
Nuklear call executing through nanobind).

Sandbox deps were added to the runClaudeInContainer Dockerfile (glfw-devel,
python3-nanobind, python3-scikit-build-core, python3-build) so this builds without
ad-hoc installs going forward.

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

- [x] Decide the build backend → **scikit-build-core + CMake + nanobind**.
- [x] Add nanobind as a build dependency and a `CMakeLists.txt` that builds
      Nuklear + the GLFW/GL3 backend + the nanobind module into one extension.
- [x] Write the C++ binding translation unit (`csrc/nuklear_ext.cpp`): structs as
      `nb::class_`, the constant groups kept as pure-Python enums, and the full
      function set (128 native functions bound, incl. out-param wrappers).
- [x] Port the `nkWrapper_*` shims (kept the C shims in `nuklearWrappers.h`, bound
      them through nanobind).
- [x] **Resolve the `callerFrameInfo` widget-identity hack** → kept in Python; the
      C++ layer exposes the `*_hashed` functions, the Python shim supplies the hash.
- [x] Keep the public API stable: `import pynuklear as nk`, `nk.NuklearContext`,
      `nk.Rect(...)`, `nuklear.button_label(...)` etc. all preserved.
- [x] Port the GLFW3 backend wrapper (`glfw3.py`) — `glfw3_render()`'s OpenGL-state
      save/restore retained; window pointer bridged via its integer address.
- [x] **Get `demo()` running against the nanobind build (acceptance test).** Runs
      end-to-end headless (full `overview` UI + the triangle). Done as part of this:
      - replaced the `pyMatrixStack` dependency with a numpy-only matrix stack
        (`demo/glfw_opengl3/matrixstack.py`); removed pyMatrixStack from
        `pyproject.toml`/`requirements.txt`/`setup.py`;
      - adapted `overview.py`'s `edit_string` call sites to the new str-based signature;
      - added a `PYNUKLEAR_DEMO_MAX_FRAMES` env hook to `demo()` for headless/CI runs.
      Headless recipe (software GL): `PYOPENGL_PLATFORM=glx LIBGL_ALWAYS_SOFTWARE=1
      PYNUKLEAR_DEMO_MAX_FRAMES=10 xvfb-run -a python -c "import OpenGL;
      OpenGL.ERROR_CHECKING=False; from pynuklear.demo.glfw_opengl3.demo import demo; demo()"`.
      (PYOPENGL_PLATFORM/ERROR_CHECKING are headless-only knobs — not needed on a real
      display, and not baked into the code.)
- [x] Remove the dead ctypes path: deleted `setup.py`, `MANIFEST.in`, and the old
      `contrib/nuklear/nuklearGLFWOpenGL{2,3}.c` extension TUs (superseded by
      `pyproject.toml` + `csrc/`); rebuild + import + demo re-verified after removal.
      README/CLAUDE updated to the nanobind mechanism.

## Remaining / open

- **GUI acceptance:** run `demo()` on a machine with a display; fix any runtime
  mismatches (most likely the `edit_string` call sites and any struct field the
  demo reads back).
- **Coverage:** a few exotic/never-bound originals were intentionally skipped
  (`nk_input_glyph`/`nk_input_unicode` — already commented out in the old code;
  `nk_labelf` variadic → routed to `nk_label` with a preformatted string). Add if a
  demo needs them.
- **OpenGL2 backend** (`nuklearGLFWOpenGL2.c`) is not built by the new CMake — GL3
  only, matching what the old `setup.py` actually compiled.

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
