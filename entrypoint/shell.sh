# Activate the venv, (re)build + editable-install pyNuklear against the live
# bind-mounted tree, then drop into an interactive shell. The first build is
# slow; scikit-build-core caches the CMake build dir so later ones are quick.
export VIRTUAL_ENV_DISABLE_PROMPT=1
source /venv/bin/activate
cd /pyNuklear/
uv pip install --python $(which python) --no-build-isolation -e .
exec bash
