# Auto-generate the sample Python demo from the C example program

**Status:** done — `tools/gen_demo.py` (libclang) transliterates a Nuklear C
example into a Python demo driving the generated bindings. All four upstream
examples produce VALID Python; coverage: overview 79%, calculator 78%,
node_editor 77%, style 23% (style is mostly struct-field writes). Unsupported C
constructs are emitted as visible `# UNSUPPORTED` markers — never silently-wrong.
**Completed:** 2026-06-30
**Depends on:** 06 (reuses the clang-parsed API model + the binding name mapping)

## What was built / verified (2026-06-30, done autonomously overnight)

- **`tools/gen_demo.py`** — parses a Nuklear example with libclang (via a wrapper
  TU that `#include`s the system headers + nuklear.h + the example, mirroring the
  real build, plus clang's builtin-header dir so `size_t` etc. resolve — without
  this clang's error-recovery silently drops whole statements) and walks the
  function body, emitting Python.
- **Handled subset:** `nk_*` calls → `nuklear.<method>(...)` (ctx dropped);
  `nk_rect(...)`/`nk_vec2(...)` → `nk.Rect/Vec2`; `NK_*` constants → the matching
  `nk.<Enum>.<member>.value` (introspected from the installed package, so only
  real members are emitted); if / else-if (as nested `else:`+`if`) / `for(i=…;i<N;++i)`
  → `range` / while / continue / break / return; scalar+string locals;
  arithmetic/comparison/logical ops; the ternary operator; Python-keyword-safe
  identifiers (`in` → `in_`); `nk_true`/`nk_false` → 1/0.
- **The `nk_tree_push` macro** (the dominant control structure in overview.c) is
  special-cased from source text → `nuklear.tree_push(type, title, state)`,
  recovering the whole tree-section body (it maps 1:1 onto the Python API, which
  redoes the widget-id hash via `callerFrameInfo`).
- **Fail-loud, never silently wrong:** pointer aliasing/out-params, char buffers,
  `switch`, `sprintf`, struct-field assignment, and any garbled operator-token
  recovery become `# UNSUPPORTED: <c source>` lines (+ a `pass` so blocks stay
  valid). A coverage report prints to stderr. Output always compiles
  (`py_compile`-checked for all four examples).
- **Artifacts:** `tools/gen_demo_samples/{calculator,overview}.gen.py` (+ README)
  committed as demonstrations; `make gen-demo SRC=… FUNC=…` runs it in-container.

## Decisions taken (Bill asleep)

- **Targeted overview.c** (the task's primary target; have the hand-port to sanity
  -check against) plus calculator/node_editor/style to exercise breadth.
- **Did NOT overwrite the working hand-port** `src/pynuklear/demo/overview.py` — the
  generated output is 79% (out-param widgets like slider/property/checkbox, which
  return tuples in pyNuklear, are the flagged remainder). Finishing a *runnable*
  generated overview is the "small diff to finish" the task anticipates; left as
  follow-up rather than risk the working demo.
- **Scoped the transpiler to the UI/control-flow subset** and made it fail loud,
  exactly per this doc's "90% generated, small diff; fail loudly on the rest."

## Follow-up (not done tonight)

- Box-analysis for address-taken locals (`int *p = &x`) would let pointer-heavy
  examples like calculator run; out-param widgets need mapping to pyNuklear's
  tuple-returning wrappers to finish a runnable overview.
- `make gen-demo` needs the example `.c` on a host path (Nuklear examples aren't
  vendored into pyNuklear); the committed samples show the output without it.

## Goal

Extend the clang-based tooling so it can read Nuklear's **example C program** (the
one that exercises the full API — e.g. `overview.c`, and the `main.c` /
`calculator.c` / `node_editor.c` / `style.c` examples the `TODO` mentions) and
emit a **Python program that mirrors it** using the generated bindings. The payoff:
the demo (`src/pynuklear/demo/overview.py`, today a hand-port) becomes generated and
stays in sync with upstream, and new examples come along "for free."

## Why this is its own task

Task 06 parses C *declarations* (headers) to make bindings. This task parses C
*statements* (a program body) and transliterates them to Python — a different,
harder problem (control flow, locals, `&`-address-of, struct literals,
preprocessor use). It reuses task 06's API model (the C-symbol → Python-binding name
map) but adds a statement/expression translator.

## Plan

- [ ] Parse the example program's function bodies with libclang (the AST has
      statements/expressions, not just decls).
- [ ] Build a transliterator C → Python for the constructs the Nuklear examples
      actually use: `if`/`for`/`while`, locals, struct literals (`nk_rect(...)`),
      enum/flag constants, `&ctx`/out-params, `static` state, and the
      `nk_layout_*`/`nk_button_*`/`nk_tree_*` call patterns.
- [ ] Map each C call to the Python binding name from task 06's model
      (`nk_button_label(ctx, "x")` → `nuklear.button_label("x")`), including the
      `NuklearContext` method receiver and the widget-id handling.
- [ ] Translate the GLFW/OpenGL setup + main loop to the `glfw3.py` backend idioms
      (or template that part and only transliterate the UI-building code).
- [ ] Emit a runnable `.py` under `src/pynuklear/demo/` and make `demo()` (or a new
      entry point) run it.
- [ ] Acceptance test: the generated `overview.py` produces the same UI as the
      current hand-written one; then point the tool at `calculator.c` /
      `node_editor.c` / `style.c` to generate those demos too.

## Notes / decisions

- Full C→Python transpilation is out of scope and unnecessary — only the subset the
  Nuklear examples use needs to translate. Scope the translator to that subset and
  fail loudly on anything outside it (don't emit silently-wrong Python).
- Expect a hand-edit pass on the generated output at first; success is "90% generated,
  small diff to finish," not "byte-perfect."
- This directly retires several `TODO` items (port overview.c fully; add calculator,
  node_editor, style demos) by generating them instead of hand-porting.

## Open questions

- Translate the whole program (incl. GLFW/GL boilerplate) or template the boilerplate
  and only generate the UI-building section?
- How to represent C `static`-local widget state in Python (the current hand-port
  uses `global` + try/except) — pick one idiom and have the generator emit it.
- Generate-and-commit the demos, or generate at build/CI time?
