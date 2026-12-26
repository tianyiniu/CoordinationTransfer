#!/usr/bin/env bash
# Install the serving stack for CUDA 13 into the current Python environment. The last package
# list covers A6000 (sm80), H100 (sm90a) and RTX PRO 6000 Blackwell (sm120f).
set -euo pipefail
python3 -m pip install vllm==0.35.0
fi_version=0.7.6.post1
python3 -m pip install --index-url https://flashinfer.ai/whl/cu130 --no-deps \
    "flashinfer-jit-cache==$fi_version" "flashinfer-jit-cache-sm80==$fi_version" \
    "flashinfer-jit-cache-sm90a==$fi_version" "flashinfer-jit-cache-sm120f==$fi_version"
