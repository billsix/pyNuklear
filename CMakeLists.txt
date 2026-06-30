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

# --- the extension ---------------------------------------------------------
# Two translation units: the C implementation (Nuklear + gl3w + GLFW backend,
# compiled as C) and the nanobind bindings (C++). Keeping the C impl out of the
# C++ TU avoids compiling Nuklear's C source under a C++ compiler.
nanobind_add_module(_nuklearc
  STABLE_ABI
  csrc/nuklear_impl.c
  csrc/nuklear_ext.cpp)

target_include_directories(_nuklearc PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/contrib/nuklear")

target_link_libraries(_nuklearc PRIVATE glfw OpenGL::GL ${CMAKE_DL_LIBS})

install(TARGETS _nuklearc LIBRARY DESTINATION pynuklear)
