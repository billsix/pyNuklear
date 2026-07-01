# pyNuklear

Python bindings to the [Nuklear](https://github.com/Immediate-Mode-UI/Nuklear)
immediate-mode GUI library — a single-header, dependency-free ANSI-C GUI toolkit.

The vendored copy of Nuklear is version **1.32.0**.

> **This project is no longer maintained.** I recommend instead using the
> excellent [pyimgui](https://github.com/swistakm/pyimgui): it is better
> supported, and works on macOS, Windows, and Linux. pyNuklear was developed
> and tested on Linux only.

License: MIT. Author: William Emerison Six (<billsix@gmail.com>).

## What it does

Nuklear is an *immediate-mode* GUI: instead of building a retained widget tree,
you re-describe the entire UI every frame inside your render loop. pyNuklear
exposes that C API to Python and ships a GLFW + OpenGL 3 rendering backend so you
can draw a Nuklear UI on top of (or alongside) your own OpenGL rendering.

## How the binding works

pyNuklear does **not** link against a system-installed Nuklear. Nuklear is
header-only, so the build compiles it into a [nanobind](https://github.com/wjakob/nanobind)
extension (`pynuklear._nuklearc`), built by scikit-build-core + CMake. Two
translation units keep Nuklear's C source out of the C++ compiler:

1. `csrc/nuklear_impl.c` — compiled as **C**: `#define`s `NK_IMPLEMENTATION`
   (+ `NK_GLFW_GL3_IMPLEMENTATION`) and includes Nuklear's header, the gl3w
   loader, and the GLFW/GL3 backend, baking the whole library + renderer into one
   object. Links against `glfw`.
2. `csrc/nuklear_ext.cpp` — compiled as **C++**: the nanobind bindings. It sees
   only nuklear.h *declarations* (matching `NK_INCLUDE_*` defines keep the struct
   layouts identical across the two units).

`src/pynuklear/nuklear.py` is then a thin Python layer over `_nuklearc`: it
re-exports the struct types, keeps the enums and the `NuklearContext` method API,
and keeps the source-location widget-id trick. (Earlier versions used a
hand-written `ctypes` layer over a `setup.py`-built extension; that was replaced
by the nanobind build.)

### The bindings are generated from nuklear.h

Most of the ~230 function bindings are **generated**, not hand-written.
`tools/gen_bindings.py` parses `contrib/nuklear/nuklear.h` with **libclang** and
emits `csrc/nuklear_ext_generated.inc` (the simple functions); `nuklear_ext.cpp`
hand-writes only the value structs, the GLFW backend, and the ~11 functions that
need special shapes (out-params returning tuples, the `str`-based `edit_string`,
`nk_combo`, …). The generated `.inc` is **gitignored and regenerated at build
time** by CMake when `python3-clang` is available (and is shipped in the sdist for
users who don't have libclang). So building from source effectively needs
`python3-clang` — except when building from an sdist that already ships the file.

```sh
make generate          # regenerate the .inc from nuklear.h (in-container)
make check-generated   # assert it's up to date with nuklear.h
```

`tools/gen_demo.py` is a companion that transliterates a Nuklear example C file
into a Python demo. `make gen-demo` runs it on the vendored public-domain
`tools/gen_demo_samples/calculator.c` by default; point it at another example with
`make gen-demo SRC=/path/to/overview.c FUNC=overview`.

## Installation

Requires a C/C++ compiler, CMake, GLFW development headers, and the Python build
toolchain (scikit-build-core + nanobind are pulled in automatically as build
dependencies).

```sh
# system prerequisites (Fedora example)
sudo dnf install gcc gcc-c++ cmake glfw-devel python3-devel

pip install .          # or:  pip install -e .  for a development (editable) install
```

Runtime Python dependencies (the bindings are self-contained; these are for the
GLFW3 backend helper and the bundled demo):

- `glfw`
- `numpy`
- `PyOpenGL`

## Usage

A minimal frame looks like this:

```python
import ctypes
import glfw
import OpenGL.GL as gl
import pynuklear as nk
import pynuklear.glfw3 as nkglfw3

glfw.init()
glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
window = glfw.create_window(800, 600, "pyNuklear", None, None)
glfw.make_context_current(window)

ctx = nkglfw3.glfw3_init(window, nkglfw3.GLFW3_INSTALL_CALLBACKS)
nuklear = nk.NuklearContext(ctx)

# load the default font
fontAtlas = nkglfw3.FontAtlas()
nkglfw3.glfw3_font_stash_begin(ctypes.byref(fontAtlas))
nkglfw3.glfw3_font_stash_end()

while not glfw.window_should_close(window):
    glfw.poll_events()
    nkglfw3.glfw3_new_frame()

    if nuklear.begin(title="Demo",
                     bounds=nk.Rect(50, 50, 230, 250),
                     flags=nk.PanelFlags.WINDOW_BORDER.value
                           | nk.PanelFlags.WINDOW_MOVABLE.value):
        nuklear.layout_row_static(height=30, item_width=80, columns=1)
        if nuklear.button_label("press me"):
            print("pressed")
    nuklear.end()

    nkglfw3.glfw3_render(nk.AntiAliasing.ON.value)
    glfw.swap_buffers(window)

glfw.terminate()
```

### A note on widget identity

Nuklear needs a stable unique identifier per widget. pyNuklear derives it
automatically: the wrappers inspect the caller's stack frame and use the
**caller's source filename and line number** as the widget hash. In practice this
means the *source location* of a call is the widget's identity — you do not pass
hash strings yourself, but two widgets generated from the same line (e.g. inside
a loop) may need an explicit id (see the `*_id` variants such as `tree_push_id`).

## Running the demo

The package bundles a full demo — a port of Nuklear's `overview.c` plus a
textured-triangle example rendered behind the GUI. It is exposed as the function
`demo()` (there is no console-script entry point):

```sh
python -m pynuklear.demo.glfw_opengl3.demo
# or:  python src/pynuklear/demo/glfw_opengl3/demo.py
```

### Generated demos

The Nuklear example programs (`overview`, `calculator`, …) can also be
**transliterated** from C to Python by `tools/gen_demo.py` (see "The bindings are
generated…" above) and run through a small host loop:

```sh
make gen-demos                          # regenerate src/pynuklear/demo/generated/
python -m pynuklear.demo.run overview   # run a generated demo
make demo DEMO=overview                 # ...or in-container, with display passthrough
```

The `overview` demo runs end-to-end from generated code; the others generate but
need a hand pass to run (see `tasks/08-*` for the per-demo status).

## Project layout

```
pyNuklear/
├── pyproject.toml                 # scikit-build-core + nanobind build config
├── CMakeLists.txt                 # builds the _nuklearc extension
├── requirements.txt
├── csrc/
│   ├── nuklear_impl.c             # Nuklear + gl3w + GLFW/GL3 backend (compiled as C)
│   ├── nuklear_ext.cpp            # curated nanobind bindings (structs, overrides, backend)
│   └── nuklear_ext_generated.inc  # GENERATED from nuklear.h (gitignored, built by CMake)
├── tools/
│   ├── gen_bindings.py            # libclang -> the generated .inc
│   ├── gen_demo.py                # libclang -> a Python demo from a Nuklear example .c
│   └── gen_demo_samples/          # example gen_demo.py output
├── src/pynuklear/
│   ├── __init__.py                # re-exports nuklear.*
│   ├── nuklear.py                 # Python API over _nuklearc (enums, NuklearContext)
│   ├── glfw3.py                   # GLFW + OpenGL3 backend; state-protecting render wrapper
│   └── demo/
│       ├── overview.py            # Python port of Nuklear's overview.c
│       └── glfw_opengl3/          # runnable demo (+ matrixstack.py, numpy matrices)
└── contrib/nuklear/               # vendored C sources
    ├── nuklear.h                  # Nuklear 1.32.0 (header-only)
    ├── gl3w.h / glcorearb.h       # GL loader
    ├── nuklear_glfw_gl3.h         # GLFW/GL3 backend (gl2 variant also vendored)
    └── nuklearWrappers.h          # small C shims for nested struct access
```

## Status / TODO

Development status is "3 - Alpha". Known unfinished work (see `TODO`):

- Finish creating Python enums for all of Nuklear's constants.
- Clean up the VAO, VBO, and shader program on teardown.
- Get a build working on Windows.
- Complete the binding coverage needed to fully port `overview.c`, then
  `calculator.c`, `node_editor.c`, and `style.c`.
- Protect the OpenGL2 state around rendering the way the OpenGL3 path does.
