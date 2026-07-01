# Copyright (c) 2017-2018 William Emerison Six -- MIT (see LICENSE)
"""Run a generated Nuklear demo.

The demos under ``pynuklear.demo.generated`` are produced by ``tools/gen_demo.py``
from the upstream Nuklear example C files (see ``make gen-demos``). This is a
small GLFW/OpenGL3 host that opens a window and calls the chosen demo's function
every frame -- the immediate-mode equivalent of Nuklear's own demo `main.c`.

    python -m pynuklear.demo.run                # default: overview
    python -m pynuklear.demo.run calculator     # any generated demo

Headless smoke test: set PYNUKLEAR_DEMO_MAX_FRAMES=N to render N frames and exit.
"""
import ctypes
import importlib
import os
import sys

import glfw
import OpenGL.GL as gl

import pynuklear as nk
import pynuklear.glfw3 as nkglfw3

MAX_VERTEX_BUFFER = 512 * 1024
MAX_ELEMENT_BUFFER = 128 * 1024


def _load_demo(name):
    """Import pynuklear.demo.generated.<name> and return its <name>() function."""
    try:
        mod = importlib.import_module("pynuklear.demo.generated." + name)
    except ImportError as e:
        sys.exit("no generated demo %r (run `make gen-demos`): %s" % (name, e))
    fn = getattr(mod, name, None)
    if fn is None:
        sys.exit("generated module %r has no function %r" % (name, name))
    return fn


def run(name="overview"):
    demo_fn = _load_demo(name)

    if not glfw.init():
        sys.exit("glfw.init() failed")
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, gl.GL_TRUE)

    window = glfw.create_window(800, 800, "pyNuklear: " + name, None, None)
    if not window:
        glfw.terminate()
        sys.exit("glfw.create_window() failed")
    glfw.make_context_current(window)

    ctx = nkglfw3.glfw3_init(window, nkglfw3.GLFW3_INSTALL_CALLBACKS)
    nuklear = nk.NuklearContext(ctx)

    fontAtlas = nkglfw3.FontAtlas()
    nkglfw3.glfw3_font_stash_begin(ctypes.byref(fontAtlas))
    nkglfw3.glfw3_font_stash_end()

    def on_key(win, key, scancode, action, mods):
        if key == glfw.KEY_ESCAPE and action == glfw.PRESS:
            glfw.set_window_should_close(win, True)
    glfw.set_key_callback(window, on_key)

    gl.glClearColor(0.10, 0.18, 0.24, 1.0)

    max_frames = int(os.environ.get("PYNUKLEAR_DEMO_MAX_FRAMES", "0") or 0)
    frame = 0
    while not glfw.window_should_close(window):
        frame += 1
        if max_frames and frame > max_frames:
            break
        glfw.poll_events()
        nkglfw3.glfw3_new_frame()

        width, height = glfw.get_framebuffer_size(window)
        gl.glViewport(0, 0, width, height)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

        demo_fn(nuklear)

        nkglfw3.glfw3_render(nk.AntiAliasing.ON.value,
                             MAX_VERTEX_BUFFER, MAX_ELEMENT_BUFFER)
        glfw.swap_buffers(window)

    glfw.terminate()


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "overview")
