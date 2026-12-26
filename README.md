# CoordinationTransfer

Learn short coordination skills for groups of LLM agents on six tasks (HiddenBench, AgentsNet matching, coloring and vertex cover, CalBench, Hanabi), then test whether they transfer to other models. `run.sh` runs our skill search and a zero-shot baseline. `skillopt.sh` runs SkillOPT-Scaled on the same tasks and splits.

The fixed instances and splits live in `data/`. The benchmark engines and SkillOPT trainer are local extracts under `external/`. See `NOTICE` for revisions, licenses and attribution. Run all commands from this directory.

## Setup

Requires Linux, Bash 5.1+, g++, curl, flock and one of:

- [uv](https://docs.astral.sh/uv/), which downloads Python 3.12 if needed.
- Python 3.12 or newer with `venv` and pip. The setup scripts use `python3.12` when uv is missing. Set `PYTHON` for another path, e.g. `PYTHON=python3 bash setup.sh`. On Debian and Ubuntu, `venv` may need `apt install python3.12-venv`.

```bash
bash setup.sh
bash run.sh search --check
bash run.sh zero-shot --check
bash skillopt.sh --check
```

`setup.sh` installs the pinned packages in `requirements.txt` into `.venv`, which all tasks share, and compiles the Hanabi engine. The checks validate the data, splits and settings without a model server or API key.

For the Luna tests, put `OPENAI_API_KEY=...` in `.env` in this directory. Git ignores that file.

## Serving

Models are served with vLLM on the same machine as the experiments. vLLM has its own environment, `.venv-vllm`. `setup_vllm.sh` targets CUDA 13 and was used on RTX A6000 (48 GB) and RTX PRO 6000 Blackwell GPUs. On other hardware, install vLLM 0.35.0 any way you like and run `deploy.sh` with it active.

```bash
bash setup_vllm.sh
source .venv-vllm/bin/activate
bash deploy.sh q9 0,1 0.90    # Qwen 9B on GPUs 0 and 1. Leave it running and use a second terminal.
```

Weights download from Hugging Face on first use.

`deploy.sh MODEL GPU_IDS [MEMORY_FRACTION]` and all experiment stages use the defaults in `scripts/model_registry.py`.

| Key | Served model | Port |
| --- | --- | ---: |
| `q4` | `Qwen/Qwen3.5-4B` | 7473 |
| `q9` | `Qwen/Qwen3.5-9B` | 7474 |
| `q27` | `Qwen/Qwen3.5-27B` | 7475 |
| `g2` (also `E2bL`) | `google/gemma-4-E2B-it` | 7476 |
| `g12` | `google/gemma-4-12B-it` | 7477 |
| `g31` | `google/gemma-4-31B-it` | 7478 |
| `oss20` | `openai/gpt-oss-20b` | 7479 |
| `oss120` | `openai/gpt-oss-120b` | 7480 |

`luna` uses the remote API. Set `MODEL_CACHE` to reuse a local model download directory. A custom serving `PORT` needs a matching experiment port. By default, Qwen 27B spans the selected GPUs and GPT-OSS 120B uses two GPUs per replica on 48 GB cards. Other deployments default to one GPU per replica. Use `TP_SIZE` to override this.

## Checking a deployed model

`env_tests/` has two scripts per model family. Each run checks only the model named by `--model`. For example, with GPT-OSS 120B:

```bash
bash deploy.sh oss120 0,1                                # terminal 1, wait until the server is ready
python3 env_tests/gpt_check_simple.py --model 120b       # terminal 2
python3 env_tests/gpt_check_tasks.py --model 120b
```

| Scripts | `--model` |
| --- | --- |
| `qwen_check_simple.py`, `qwen_check_tasks.py` | `4b`, `9b`, `27b` |
| `gemma_check_simple.py`, `gemma_check_tasks.py` | `e2b`, `12b`, `31b` |
| `gpt_check_simple.py`, `gpt_check_tasks.py` | `20b`, `120b` |

The simple check makes two chat requests with no retries or follow-ups. Qwen and Gemma run with reasoning off and then on. GPT-OSS uses low and then high reasoning effort. Each response must finish normally and match the JSON schema.

The task check runs one episode of each task concurrently and displays progress, an ETA and a final `RESULT`. Hanabi stops after five turns. AgentsNet requires every final answer to parse, regardless of correctness. Its 25% tolerance for unusable replies applies only to communication rounds. CalBench accepts an explicit empty action list and counts failed parses as unusable. `--tasks hanabi` checks a single task and `--port` sets another port. Logs are in `outputs/env_tests/<model>/<task>/log.txt`. Neither script calls Luna.

## Experiments

**By default, search and zero-shot run all six tasks and a paid Luna pass on HiddenBench and matching.** HiddenBench and the AgentsNet tasks start together. CalBench starts when HiddenBench ends and Hanabi when two AgentsNet tasks end. `skillopt.sh` uses the same order. Every finished or failed stage is appended to `<script>_history.log` in this directory, e.g. `run_history.log`. When all experiments have succeeded, its last line is `——— ALL EXPERIMENTS COMPLETE ———`. The following examples run locally.

```bash
FINAL_PASS=0 bash run.sh search                      # All six tasks, Qwen 9B
FINAL_PASS=0 COORD_DEFAULT=g12 bash run.sh search    # All six tasks, Gemma 4 12B
FINAL_PASS=0 SEARCH_TASKS="hiddenbench matching" bash run.sh search
FINAL_PASS=0 SEARCH_TASKS="coloring vertex_cover" bash run.sh search
FINAL_PASS=0 SEARCH_TASKS="calbench hanabi" bash run.sh search
FINAL_PASS=0 bash run.sh zero-shot
```

Set `COORD_DEFAULT` to any local key above. Override individual stages with `AGENT_MODEL`, `REFLECTOR_MODEL`, `SELECTION_MODEL`, `TRANSFER_MODEL`, `FINAL_MODEL` and their corresponding `*_PORT` settings. The first transfer target defaults to the agent. `FINAL_PASS=1` adds a second target on every selected task. With the default policy, `GAME_FINAL=1` adds it on CalBench and Hanabi. Limit concurrency with `HB_MAX_WORKERS`, `AN_WORKERS`, `CALBENCH_WORKERS` and `HANABI_WORKERS`.

Search uses 15 attempts, two repeats per search instance and strict improvement on the full search split. The best three candidates compete against a blank skill on dev with four repeats. Only a positive dev gain advances to testing. Zero-shot uses three search examples, no trajectories and no dev selection. Hanabi examples show the starting player's view. Both methods test the frozen skill and blank control with three repeats per held-out instance.

| Task | Rules × words per rule | Minibatch | Discovery score | Selection and test score |
|---|---:|---:|---|---|
| HiddenBench | 5 × 60 | 3 | Correct vote share | Correct vote share |
| Matching, coloring, vertex cover | 10 × 100 | 3 | Node accuracy | Graph solve rate |
| CalBench | 10 × 100 | 6 | Gated score | Gated score |
| Hanabi | 10 × 100 | 3 | Cards played successfully | HLE score out of 25 |

CalBench scores partial schedules by the fraction scheduled. A full schedule earns one plus the normalized cost score. Hanabi scores zero when all lives are lost.

### Launchers

`launchers/` has ready-made runs of all six tasks for the larger models. They make no Luna calls. `--check` validates the setup offline.

| Launcher | Method | Model | Deploy first |
| --- | --- | --- | --- |
| `run_gpt120_search.sh` | Search | GPT-OSS 120B | `bash deploy.sh oss120 0,1` |
| `run_gpt120_skillopt.sh` | SkillOPT-Scaled | GPT-OSS 120B | `bash deploy.sh oss120 0,1` |
| `run_g31_search.sh` | Search | Gemma 4 31B | `bash deploy.sh g31 0,1` |
| `run_g31_skillopt.sh` | SkillOPT-Scaled | Gemma 4 31B | `bash deploy.sh g31 0,1` |

Gemma 4 31B has 62 GB of weights. On 48 GB cards, set `TP_SIZE=2` when deploying it.

## SkillOPT-Scaled

```bash
bash skillopt.sh                                     # All six tasks, Qwen 9B
COORD_DEFAULT=g2 bash skillopt.sh                    # All six tasks, Gemma 4 E2B
SKILLOPT_TASKS="calbench hanabi" bash skillopt.sh    # A subset
```

HiddenBench and matching include a paid Luna pass. `MATCHING_FINAL=0` skips it for matching and `FINAL_PASS=0` skips both.

SkillOPT writes the completion marker only after the final report validates all selected tasks and enabled transfers. Check `logs/report.log` in the run directory if validation fails. To rebuild a local-only report while ignoring any saved Luna results, use `FINAL_PASS=0 COORD_DEFAULT=oss120 bash skillopt.sh --report` with the appropriate model key.

SkillOPT uses four epochs of two updates, its own document format and dev gate. It retains the original AgentsNet parser and selects on all-five success for CalBench. The game report also includes the gated score. Search and zero-shot use stable-v1 parsing on AgentsNet. Account for this difference when comparing methods.

## Results

Search and zero-shot write to `outputs/<method>/<source>/<task>/`. Read `test.json` and, when enabled, `final/test.json`. Rerun the same command to resume. Use a fresh `SEARCH_OUT` for a new configuration. SkillOPT writes to `outputs/skillopt_scaled_<model>/` with `RESULTS.md` and per-task scores. Use `SKILLOPT_OUT` to change the suite directory. No previous runs are bundled. Sampling is not seeded, so scores vary between runs.
