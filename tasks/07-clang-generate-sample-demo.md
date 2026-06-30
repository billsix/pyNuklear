# Auto-generate the sample Python demo from the C example program

**Status:** proposed — not started (needs go-ahead before implementation)
**Created:** 2026-06-30
**Depends on:** 06 (reuses the clang-parsed API model + the binding name mapping)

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
