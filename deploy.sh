#!/usr/bin/env bash
# Serve one model with the vllm of the current environment.
# GPT-OSS 120B and Gemma 4 31B have 62 to 65 GB of weights. On cards below 90 GB (H100 80 GB, A6000), each copy spans two
# GPUs to leave room for the KV cache, so four H100s serve two copies. TP_SIZE overrides the GPUs per copy.
# MODEL_PATH loads the weights from a folder that holds this model's config.json. MODEL_CACHE sets the download folder.
set -euo pipefail
model=${1:?Usage: bash deploy.sh MODEL GPU_IDS [MEMORY_FRACTION]}
devices=${2:?Specify GPU IDs, e.g. 0 or 0,1}
memory=${3:-0.90}
[[ $devices =~ ^[0-9]+(,[0-9]+)*$ ]] || { echo 'Invalid GPU list.' >&2; exit 2; }
IFS=, read -ra ids <<< "$devices"
read -r key name port context < <(cd "$(dirname "$0")/scripts" && python3 -B -c '
from model_registry import resolve
import sys
try:
    model = resolve(sys.argv[1])
except ValueError as exc:
    sys.exit(str(exc))
if not model.local:
    sys.exit("Only local models can be deployed.")
print(model.key, model.name, model.port, model.context_length)' "$model")

tp=1
seqs=512
options=(--language-model-only)
case "$key" in
    q4|q9) parser=qwen3 ;;
    q27) parser=qwen3; tp=${#ids[@]}; seqs=128; options+=(--disable-custom-all-reduce) ;;
    g2|g12|g31) parser=gemma4; options+=(--default-chat-template-kwargs '{"enable_thinking": true}') ;;
    oss20|oss120) parser=openai_gptoss; seqs=128; options=() ;;
    *) echo "No deployment settings for $key" >&2; exit 2 ;;
esac
gpu_info=$(nvidia-smi -i "$devices" --query-gpu=compute_cap,memory.total --format=csv,noheader,nounits)
kv=(--kv-cache-dtype fp8)
while IFS=', ' read -r cap mib; do
    [[ $cap =~ ^[0-9]+\.[0-9]$ && $mib =~ ^[0-9]+$ ]] || { echo 'Cannot determine GPU specs.' >&2; exit 1; }
    if (( ${cap/./} < 89 )); then kv=(); fi
    if [[ $key == oss120 || $key == g31 ]] && (( mib < 90000 )); then tp=2; fi
done <<< "$gpu_info"
tp=${TP_SIZE:-$tp}
if [[ ! $tp =~ ^(1|2|4|8)$ ]] || (( ${#ids[@]} % tp != 0 )); then
    echo "$name is set to use $tp GPU(s) per copy, which must be 1, 2, 4 or 8 and divide the ${#ids[@]} GPU(s) given. Set TP_SIZE to change it." >&2
    exit 2
fi
source=${MODEL_PATH:-$name}
if [[ -n ${MODEL_PATH:-} ]]; then
    [[ -f $MODEL_PATH/config.json ]] || { echo "No config.json in MODEL_PATH $MODEL_PATH" >&2; exit 2; }
    options+=(--served-model-name "$name")  # the experiments ask for the model by this name
fi
if [[ -n ${MODEL_CACHE:-} ]]; then options+=(--download-dir "$MODEL_CACHE"); fi
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES="$devices"
echo "$name on GPUs $devices: $((${#ids[@]} / tp)) copies with $tp GPU(s) each, port ${PORT:-$port}, weights from $source"
exec vllm serve "$source" --host localhost --port "${PORT:-$port}" \
    --max-model-len "$context" --tensor-parallel-size "$tp" --data-parallel-size "$((${#ids[@]} / tp))" \
    --enable-prefix-caching --reasoning-parser "$parser" \
    --structured-outputs-config '{"backend": "xgrammar", "disable_any_whitespace": true}' \
    --gpu-memory-utilization "$memory" --max-num-seqs "${MAX_NUM_SEQS:-$seqs}" \
    --max-num-batched-tokens 8192 "${kv[@]}" "${options[@]}" --async-scheduling
