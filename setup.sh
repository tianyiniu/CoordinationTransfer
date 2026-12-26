#!/usr/bin/env bash
# Install the environment shared by all tasks into .venv and compile the Hanabi engine. Uses uv if present, else pip.
set -euo pipefail
cd "$(dirname "$0")"
source scripts/venv.sh
make_venv .venv
"${install[@]}" -r requirements.txt
hle=external/hanabi/hanabi_learning_environment
"${CXX:-g++}" -O2 -std=c++11 -fPIC -shared -I"$hle/hanabi_lib" "$hle"/{pyhanabi.cc,hanabi_lib/*.cc} -o "$hle/libpyhanabi.so"
