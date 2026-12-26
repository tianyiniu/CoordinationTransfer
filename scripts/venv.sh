# Sourced by setup.sh and setup_vllm.sh. make_venv DIR creates the environment and sets the install command,
# using uv when available and otherwise Python 3.12 (or $PYTHON) with pip.
make_venv() {
    local py=$1/bin/python
    if command -v uv >/dev/null; then
        [[ -x $py ]] || uv venv "$1" --python 3.12.12
        install=(uv pip install --python "$py")
        return
    fi
    if [[ ! -x $py ]]; then
        local base=${PYTHON:-python3.12}
        "$base" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null ||
            { echo "Without uv, setup needs Python 3.12 or newer. Install python3.12 or set PYTHON to its path." >&2; exit 1; }
        "$base" -m venv "$1"
    fi
    "$py" -m pip --version >/dev/null 2>&1 || "$py" -m ensurepip  # uv environments have no pip
    install=("$py" -m pip install)
}
