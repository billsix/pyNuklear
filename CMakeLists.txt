cmake_minimum_required(VERSION 3.15...3.30)
project(pynuklear LANGUAGES C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# --- Python + nanobind -----------------------------------------------------
if (NOT SKBUILD)
  message(STATUS "Building outside scikit-build-core (manual cmake invocation)")
endif()

find_package(Python 3.8
  REQUIRED COMPONENTS Interpreter Development.Module)

# Locate nanobind shipped with the active Python environment.
execute_process(
  COMMAND "${Python_EXECUTABLE}" -m nanobind --cmake_dir
  OUTPUT_STRIP_TRAILING_WHITESPACE OUTPUT_VARIABLE nanobind_ROOT)
find_package(nanobind CONFIG REQUIRED)

# --- native deps -----------------------------------------------------------
find_package(glfw3 REQUIRED)
find_package(OpenGL REQUIRED)

# --- generated bindings ----------------------------------------------------
# csrc/nuklear_ext_generated.inc is produced from nuklear.h by libclang
# (tools/gen_bindings.py) and is NOT committed. Regenerate it at build time when
# python3-clang is available; otherwise require a pre-generated copy (e.g. one
# shipped in an sdist) so end users without libclang can still build.
set(GEN_INC "${CMAKE_CURRENT_SOURCE_DIR}/csrc/nuklear_ext_generated.inc")
set(GEN_PY  "${CMAKE_CURRENT_SOURCE_DIR}/tools/gen_bindings.py")
execute_process(
  COMMAND "${Python_EXECUTABLE}" -c "import clang.cindex"
  RESULT_VARIABLE _have_libclang OUTPUT_QUIET ERROR_QUIET)
if(_have_libclang EQUAL 0)
  add_custom_command(
    OUTPUT "${GEN_INC}"
    COMMAND "${Python_EXECUTABLE}" "${GEN_PY}"
    DEPENDS "${GEN_PY}" "${CMAKE_CURRENT_SOURCE_DIR}/contrib/nuklear/nuklear.h"
    COMMENT "Generating nanobind bindings from nuklear.h (libclang)"
    VERBATIM)
  add_custom_target(generate_bindings DEPENDS "${GEN_INC}")
elseif(NOT EXISTS "${GEN_INC}")
  message(FATAL_ERROR
    "csrc/nuklear_ext_generated.inc is missing and python3-clang (libclang) is "
    "not available to generate it. Install python3-clang, or run "
    "`python tools/gen_bindings.py` / `make generate` first.")
endif()

# --- the extension ---------------------------------------------------------
# Two translation units: the C implementation (Nuklear + gl3w + GLFW backend,
# compiled as C) and the nanobind bindings (C++). Keeping the C impl out of the
# C++ TU avoids compiling Nuklear's C source under a C++ compiler.
nanobind_add_module(_nuklearc
  STABLE_ABI
  csrc/nuklear_impl.c
  csrc/nuklear_ext.cpp)

# nuklear_ext.cpp #includes the generated .inc: rebuild it when the .inc changes,
# and (when generating) make the module wait for generation to finish.
set_source_files_properties(csrc/nuklear_ext.cpp PROPERTIES OBJECT_DEPENDS "${GEN_INC}")
if(TARGET generate_bindings)
  add_dependencies(_nuklearc generate_bindings)
endif()

target_include_directories(_nuklearc PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/contrib/nuklear")

target_link_libraries(_nuklearc PRIVATE glfw OpenGL::GL ${CMAKE_DL_LIBS})

install(TARGETS _nuklearc LIBRARY DESTINATION pynuklear)
