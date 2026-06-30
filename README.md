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
header-only, so instead:

1. `setup.py` compiles a C extension module named `pynuklearc` from
   `contrib/nuklear/nuklearGLFWOpenGL3.c`. That `.c` file `#define`s
   `NK_IMPLEMENTATION` and includes Nuklear's header plus the GLFW/GL3 backend,
   baking the whole library and renderer into one shared object. It links against
   `glfw`.
2. At import time, `pynuklear/nuklear.py` loads that same shared object back via
   `ctypes.CDLL(...)` and declares each Nuklear function's argument and return
   types.

So the build compiles Nuklear into a Python extension, and the runtime `dlopen`s
it through ctypes.

## Installation

Requires a C compiler, GLFW development headers, and the Python build toolchain.

```sh
# system prerequisites (Fedora example)
sudo dnf install gcc glfw-devel python3-devel

pip install -r requirements.txt
pip install .          # or:  pip install -e .  for a development install
```

Python dependencies (see `requirements.txt`):

- `glfw`
- `numpy`
- `pyMatrixStack`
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
python -c "from pynuklear.demo.glfw_opengl3.demo import demo; demo()"
```

## Project layout

```
pyNuklear/
├── setup.py                       # builds the `pynuklearc` C extension + packaging
├── requirements.txt
├── src/pynuklear/
│   ├── __init__.py                # re-exports nuklear.*
│   ├── nuklear.py                 # the ctypes bindings (the core of the project)
│   ├── glfw3.py                   # GLFW + OpenGL3 backend; state-protecting render wrapper
│   └── demo/
│       ├── overview.py            # Python port of Nuklear's overview.c
│       └── glfw_opengl3/          # runnable demo + textured-triangle example
└── contrib/nuklear/               # vendored C sources
    ├── nuklear.h                  # Nuklear 1.32.0 (header-only)
    ├── nuklear_glfw_gl2.h / _gl3.h
    ├── nuklearGLFWOpenGL2.c / OpenGL3.c   # extension translation units
    └── nuklearWrappers.h          # small C shims ctypes can't reach directly
```

## Status / TODO

Development status is "3 - Alpha". Known unfinished work (see `TODO`):

- Finish creating Python enums for all of Nuklear's constants.
- Clean up the VAO, VBO, and shader program on teardown.
- Get a build working on Windows.
- Complete the binding coverage needed to fully port `overview.c`, then
  `calculator.c`, `node_editor.c`, and `style.c`.
- Protect the OpenGL2 state around rendering the way the OpenGL3 path does.
