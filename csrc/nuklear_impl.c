/* pyNuklear - C implementation translation unit.
 *
 * This file compiles Nuklear (header-only), the gl3w loader, and the GLFW/GL3
 * backend as plain C -- exactly the configuration the old ctypes build used
 * (see contrib/nuklear/nuklearGLFWOpenGL3.c).  It is built as its OWN C
 * translation unit and linked together with the nanobind C++ bindings
 * (nuklear_ext.cpp).  Keeping the implementation in C avoids compiling
 * Nuklear's C source under a C++ compiler (implicit void* conversions etc.).
 *
 * The nanobind layer only ever sees the *declarations* from nuklear.h /
 * nuklear_glfw_gl3.h, so the struct layouts must match -- both sides define
 * the same NK_INCLUDE_* macros before including the header.
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdarg.h>
#include <string.h>
#include <math.h>
#include <assert.h>
#include <limits.h>
#include <time.h>

#define GL3W_IMPLEMENTATION
#include "gl3w.h"

#include <GLFW/glfw3.h>

#define NK_INCLUDE_FIXED_TYPES
#define NK_INCLUDE_STANDARD_IO
#define NK_INCLUDE_STANDARD_VARARGS
#define NK_INCLUDE_DEFAULT_ALLOCATOR
#define NK_INCLUDE_VERTEX_BUFFER_OUTPUT
#define NK_INCLUDE_FONT_BAKING
#define NK_INCLUDE_DEFAULT_FONT

#define NK_IMPLEMENTATION
#define NK_GLFW_GL3_IMPLEMENTATION
#include "nuklear.h"
#include "nuklear_glfw_gl3.h"
#include "nuklearWrappers.h"
