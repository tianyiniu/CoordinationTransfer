#!/usr/bin/env bash
# Serving stack for CUDA 13, kept apart from the experiment environment. Built for the A6000 and RTX PRO 6000 Blackwell.
set -euo pipefail
cd "$(dirname "$0")"
source scripts/venv.sh
make_venv .venv-vllm
"${install[@]}" vllm==0.35.0
fi_version=0.7.6.post1
"${install[@]}" --index-url https://flashinfer.ai/whl/cu130 --no-deps \
    "flashinfer-jit-cache==$fi_version" "flashinfer-jit-cache-sm120f==$fi_version" "flashinfer-jit-cache-sm80==$fi_version"
