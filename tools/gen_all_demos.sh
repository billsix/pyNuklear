#!/usr/bin/env bash
# Regenerate every demo under src/pynuklear/demo/generated/ from the vendored
# Nuklear example C files. Run via `make gen-demos`.
set -e
cd "$(dirname "$0")/.."
mkdir -p src/pynuklear/demo/generated
gen() { python tools/gen_demo.py "tools/gen_demo_samples/$1.c" "$2" \
            -o "src/pynuklear/demo/generated/$2.py"; }
gen calculator  calculator
gen overview    overview
gen node_editor node_editor
gen style       set_style
echo "generated demos -> src/pynuklear/demo/generated/ (run: python -m pynuklear.demo.run <name>)"
