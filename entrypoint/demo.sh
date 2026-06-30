# Build + editable-install, then launch the GLFW/OpenGL3 demo. Needs an X or
# Wayland display passed through from the host (the Makefile `demo` target wires
# that up).
export VIRTUAL_ENV_DISABLE_PROMPT=1
source /venv/bin/activate
cd /pyNuklear/
uv pip install --python $(which python) --no-build-isolation -e .
exec python -m pynuklear.demo.glfw_opengl3.demo
