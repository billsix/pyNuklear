# Build + editable-install, then launch a demo. With PYNUKLEAR_DEMO=<name> set
# (e.g. `make demo DEMO=overview`) it generates+runs that Nuklear example via the
# transpiler; otherwise it runs the bundled hand-written triangle+overview demo.
# Needs an X or Wayland display passed through (the Makefile demo target wires it).
export VIRTUAL_ENV_DISABLE_PROMPT=1
source /venv/bin/activate
cd /pyNuklear/
uv pip install --python $(which python) --no-build-isolation -e .
if [ -n "$PYNUKLEAR_DEMO" ]; then
    bash tools/gen_all_demos.sh
    exec python -m pynuklear.demo.run "$PYNUKLEAR_DEMO"
fi
exec python -m pynuklear.demo.glfw_opengl3.demo
