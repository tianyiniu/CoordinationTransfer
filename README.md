# CoordinationTransfer

Learn short coordination skills for groups of LLM agents on six tasks (HiddenBench, AgentsNet matching, coloring and vertex cover, CalBench, Hanabi), then test whether they transfer to other models. `run.sh` runs our skill search and a zero-shot baseline. `skillopt.sh` runs SkillOPT-Scaled, `trace2skill.sh` runs Trace2Skill and `gepa.sh` runs GEPA on the same tasks and splits.

The fixed instances and splits live in `data/`. The benchmark engines, the SkillOPT trainer and the GEPA engine are local extracts under `external/`. See `NOTICE` for revisions, licenses and attribution. Run all commands from this directory.

## Setup

Requires Linux, Bash 5.1+, flock, and Python 3.12 or newer with pip. Every script installs into and runs with the Python environment that is active when you call it (`python3` on your `PATH`). Activate the one you want to use first.

```bash
bash setup.sh
bash run.sh search --check
bash run.sh zero-shot --check
bash skillopt.sh --check
```

`setup.sh` installs the packages in `requirements.txt`. It sets minimum versions only, so newer ones already in the environment are kept. The checks validate the data, splits and settings without a model server or API key.

No script calls Luna by default. For the optional Luna tests, put `OPENAI_API_KEY=...` in `.env` in this directory. Git ignores that file.

## Serving

Models are served with vLLM on the same machine as the experiments. `setup_vllm.sh` installs it into the same environment. It targets CUDA 13 (`nvidia-smi` must show CUDA 13.0 or newer) and includes kernels for RTX A6000, H100 and RTX PRO 6000 Blackwell GPUs. On other hardware, install vLLM 0.35.0 any way you like.

```bash
bash setup_vllm.sh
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

`luna` uses the remote API. Set `MODEL_PATH` to load the weights from a folder that holds the model's `config.json`, or `MODEL_CACHE` to choose the Hugging Face download directory. A custom serving `PORT` needs a matching experiment port. By default, Qwen 27B spans the selected GPUs, and GPT-OSS 120B and Gemma 4 31B use two GPUs per replica on cards below 90 GB, such as the 80 GB H100. Other deployments default to one GPU per replica. Use `TP_SIZE` to override this.

## Checking a deployed model

`env_tests/` has two scripts per model family. Each run checks only the model named by `--model`. For example, with GPT-OSS 120B:

```bash
bash deploy.sh oss120 0,1,2,3                            # terminal 1, wait until the server is ready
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

By default, search and zero-shot run all six tasks on the local model, without Luna. HiddenBench and the AgentsNet tasks start together. CalBench starts when HiddenBench ends and Hanabi when two AgentsNet tasks end. `skillopt.sh` uses the same order. Every finished or failed stage is appended to `<script>_history.log` in this directory, e.g. `run_history.log`. When all experiments have succeeded, its last line is `——— ALL EXPERIMENTS COMPLETE ———`.

```bash
bash run.sh search                      # All six tasks, Qwen 9B
COORD_DEFAULT=g12 bash run.sh search    # All six tasks, Gemma 4 12B
SEARCH_TASKS="hiddenbench matching" bash run.sh search
SEARCH_TASKS="coloring vertex_cover" bash run.sh search
SEARCH_TASKS="calbench hanabi" bash run.sh search
bash run.sh zero-shot
```

Set `COORD_DEFAULT` to any local key above. Override individual stages with `AGENT_MODEL`, `REFLECTOR_MODEL`, `SELECTION_MODEL`, `TRANSFER_MODEL`, `FINAL_MODEL` and their corresponding `*_PORT` settings. The first transfer target defaults to the agent. `FINAL_PASS=1` adds a second target, by default the paid Luna API, on every selected task. Limit concurrency with `HB_MAX_WORKERS`, `AN_WORKERS`, `CALBENCH_WORKERS` and `HANABI_WORKERS`.

Search uses 15 attempts, two repeats per search instance and strict improvement on the full search split. The best three candidates compete against a blank skill on dev with four repeats. Only a positive dev gain advances to testing. If no candidate has one, only the no-skill test is run, and `finalist` in `test.json` is null. Zero-shot uses three search examples, no trajectories and no dev selection. Hanabi examples show the starting player's view. Both methods test the frozen skill and blank control with three repeats per held-out instance.

| Task | Rules × words per rule | Minibatch | Discovery score | Selection and test score |
|---|---:|---:|---|---|
| HiddenBench | 5 × 60 | 3 | Correct vote share | Correct vote share |
| Matching, coloring, vertex cover | 10 × 100 | 3 | Node accuracy | Graph solve rate |
| CalBench | 10 × 100 | 6 | Gated score | Gated score |
| Hanabi | 10 × 100 | 3 | Cards played successfully | HLE score out of 25 |

CalBench scores partial schedules by the fraction scheduled. A full schedule earns one plus the normalized cost score. Hanabi scores zero when all lives are lost.

### Launchers

`launchers/` has ready-made runs of all six tasks for three models. They make no Luna calls. `--check` validates the setup offline.

| Launcher | Method | Model | Deploy first |
| --- | --- | --- | --- |
| `run_gpt120_search.sh` | Search | GPT-OSS 120B | `bash deploy.sh oss120 0,1,2,3` |
| `run_gpt120_skillopt.sh` | SkillOPT-Scaled | GPT-OSS 120B | `bash deploy.sh oss120 0,1,2,3` |
| `run_g31_search.sh` | Search | Gemma 4 31B | `bash deploy.sh g31 0,1,2,3` |
| `run_g31_skillopt.sh` | SkillOPT-Scaled | Gemma 4 31B | `bash deploy.sh g31 0,1,2,3` |
| `run_g12_skillopt.sh` | SkillOPT-Scaled | Gemma 4 12B | `bash deploy.sh g12 0` |
| `run_gpt120_both.sh` | Search, then SkillOPT-Scaled | GPT-OSS 120B | `bash deploy.sh oss120 0,1,2,3` |
| `run_g31_both.sh` | Search, then SkillOPT-Scaled | Gemma 4 31B | `bash deploy.sh g31 0,1,2,3` |

The `both` launchers start SkillOPT once every search task has ended, even if one of them failed. All events go to one history file, e.g. `run_g31_both_history.log`, and its completion line appears only when both methods have succeeded.

GPT-OSS 120B and Gemma 4 31B assume four 80 GB H100s each, which serve two copies with two GPUs each. Gemma 4 12B needs one GPU per copy, so `bash deploy.sh g12 0,1` serves two copies. Give models on the same machine different GPUs. On two 48 GB cards, start the 12B launcher with `HB_MAX_WORKERS=32 AN_WORKERS=4 CALBENCH_WORKERS=16 HANABI_WORKERS=32`.

## SkillOPT-Scaled

```bash
bash skillopt.sh                                     # All six tasks, Qwen 9B
COORD_DEFAULT=g2 bash skillopt.sh                    # All six tasks, Gemma 4 E2B
SKILLOPT_TASKS="calbench hanabi" bash skillopt.sh    # A subset
```

`FINAL_PASS=1` adds a paid Luna test on HiddenBench and matching. `MATCHING_FINAL=0` then leaves out matching.

SkillOPT writes the completion marker only after the final report validates all selected tasks and enabled transfers. Check `logs/report.log` in the run directory if validation fails. To rebuild the report, use `COORD_DEFAULT=oss120 bash skillopt.sh --report` with the appropriate model key. Add `FINAL_PASS=1` to include saved Luna results.

SkillOPT uses four epochs of two updates, its own document format and dev gate. It retains the original AgentsNet parser and selects on all-five success for CalBench. The game report also includes the gated score. Search and zero-shot use stable-v1 parsing on AgentsNet. Account for this difference when comparing methods.

## Trace2Skill

Deploy the model, then pass its ID to `trace2skill.sh`:

```bash
bash deploy.sh g12 0
bash trace2skill.sh g12            # add --check to validate the setup offline
```

[Trace2Skill](https://github.com/Qwen-Applications/Trace2Skill) learns from one fixed set of games instead of testing edits one at a time. The team's own model does every step, and there are no Luna calls.

1. Play each search instance twice without a skill. No existing logs are needed.
2. One analyst call per game proposes up to three additions, or none. Analysts of failed games look for the cause, analysts of successful games for what worked. In Hanabi, games above the median score count as successes.
3. Merge calls combine all proposals into one document of at most 1000 words.
4. Repeat steps 2 and 3 with seeds 0, 1 and 2. Play each document once on every dev instance and keep the best one, by the metric shown in the results table.
5. Play the held-out test set three times without and with that document.

The dev games compare only the three documents with each other, not with no skill. If no document could be written or evaluated, the results table shows the no-skill score marked as a fallback, with the reason. If the model server goes down, the task stops with an error instead.

Tasks start as in `run.sh`. Results go to `outputs/trace2skill/<model>/<task>/`, with the document in `skill.md`, dev scores in `selection.json` and test scores in `test.json`. The table is `outputs/trace2skill/<model>/RESULTS.md`. Rerun the same command to resume. Failed generations are retried and finished tasks are left as they are.

## GEPA

Deploy the model, then pass its ID to `gepa.sh`:

```bash
bash deploy.sh g12 0
bash gepa.sh g12             # add --check to validate the setup offline
bash gepa.sh g12 --export    # afterwards, copy the finished skills into final_skills/
```

[GEPA](https://github.com/gepa-ai/gepa) rewrites the whole skill in each iteration. `external/gepa` holds the part of the authors' engine that a search uses, unchanged except for two shortened `__init__.py` files. `scripts/gepa.py` connects it to the tasks. The team's own model writes the skills, and there are no Luna calls.

1. Play every dev instance twice without a skill.
2. Pick a parent skill that is best on at least one dev instance, and play it twice on three search instances.
3. Show the model the worse game of each instance with its feedback, let it write a new skill, and play that on the same three instances.
4. If the score improved, play the new skill on the whole dev set and keep it as a possible parent. Repeat until about 400 games have been requested, which includes repeated and reused ones.
5. Play the held-out test set three times without and with the best skill on dev. If that is the empty skill, the results table shows the no-skill score with an asterisk.

Our prompt adds the task setting and asks for general behavior without instance-specific facts, whereas the authors' default asks for all domain-specific facts. No-skill games already played by `run.sh search`, `baselines.sh` or `trace2skill.sh` with this model are reused.

Tasks start as in `run.sh`. Results go to `outputs/gepa/<model>/<task>/`, with the skill in `skill.md`, every kept skill in `selection.json`, the cost of each attempt in `compute.jsonl` and test scores in `test.json`. The table is `outputs/gepa/<model>/RESULTS.md`, where `RETRY` marks a task that stopped on a model failure. Rerun the same command to resume. A change to the data, prompts, model or port starts a new search, but a change to the code does not. If a code change affects the games, delete the task's folder first.

## Baselines

Deploy the model, then pass its ID to `baselines.sh`:

```bash
bash deploy.sh g12 0
bash baselines.sh g12
```

This plays the held-out test set of all six tasks three times under each baseline. Every text goes where a learned skill would. There are no Luna calls.

| Baseline | Text given to every agent |
| --- | --- |
| No skill | None |
| Generic advice | One or two sentences on being cooperative, communicating clearly and reasoning carefully |
| Format note | A reminder of the answer format the task already asks for |
| Zero-shot skill | Rules the same model writes from three search examples, without seeing any episode |

The texts are in `scripts/baselines.py`. Tasks start as in `run.sh`. Results go to `outputs/baselines/<model>/<task>/test.json`, with a table in `outputs/baselines/<model>/RESULTS.md`. Rerun the same command to resume.

## Testing a skill on another model

Write the skill in a Markdown file, deploy the target model and run

```bash
python3 transfer.py --skill my_skill.md --family gpt --model 120b --task hiddenbench
```

Families and models are those in the table under "Checking a deployed model", plus `--family luna --model luna`, which is paid. Tasks are `hiddenbench`, `matching`, `coloring`, `vertex_cover`, `calbench` and `hanabi`. `--port` sets another serving port.

The file's text is added unchanged to every agent's prompt. The script plays all held-out test instances three times without and with the skill, then prints both scores and the change with 95% intervals. Results go to `outputs/transfer/<task>/<model>_<port>/<skill>_<hash>.json`. Later skills on the same model and task reuse the no-skill episodes. Rerun the same command to resume.

## Transfer experiments

`final_skills/` holds one skill per source model, method and task, in `{model_id}/{method}/{model_id}_{method}_{task}.md`. Its [README](final_skills/README.md) lists the available skills and the run each came from. To add one, save the file under that name.

| Part | Values |
| --- | --- |
| Model | `q4`, `q9`, `q27`, `g2`, `g12`, `g31`, `oss20`, `oss120` |
| Method | `GeCos`, `SkillOPT`, `Trace2Skill`, `GEPA` |
| Task | `hb` (HiddenBench), `an-c`, `an-m`, `an-v` (AgentsNet coloring, matching, vertex cover), `cb` (CalBench), `hi` (Hanabi) |

Deploy the target model, then run every transfer to it for one method:

```bash
python3 transfer_bundle.py --target q9 --method GeCos --list     # print the cells without running them
python3 transfer_bundle.py --target q9 --method GeCos
python3 transfer_bundle.py --target q9 --method GeCos --exclude "(q4, hb)" "(g12, cb)"
python3 transfer_bundle.py --target q9 --method GEPA --list
```

The sources are the other models of the target's family and weight class (light: `g2`, `q4`; middle: `q9`, `g12`, `oss20`; heavy: `q27`, `g31`, `oss120`). `--exclude` leaves out single cells, given as source model and task. Cells whose skill is not in the library yet are listed and skipped. The cells of one task run one after another within the concurrency limits of `baselines.sh`, and tasks start as in `run.sh`. Run one bundle at a time per target.

`transfer_exps.py` runs a smaller selection, such as `python3 transfer_exps.py --target q9 --source g12 --method GeCos --task hb an-c`. Both play the held-out test set three times per skill. The no-skill games are played once per target, or copied from `outputs/baselines/` or `outputs/trace2skill/` if that model already has them there.

Results go to `outputs/transfer_exps/<target>/<skill>_<port>_<hash>.json`. The hash uses the first 16 hexadecimal characters of the skill text's SHA-256 digest. Each bundle checks the saved model, port, skill text and bundle ID against its launch plan. Missing, stale or invalid results are marked `FAILED` and prevent a six-task average for that source. Rerun the same command to reuse completed episodes and regenerate the summaries.

## Results

Search and zero-shot write to `outputs/<method>/<source>/<task>/`. Read `test.json` and, when enabled, `final/test.json`. Rerun the same command to resume. Use a fresh `SEARCH_OUT` for a new configuration. SkillOPT writes to `outputs/skillopt_scaled_<model>/` with `RESULTS.md` and per-task scores. Use `SKILLOPT_OUT` to change the suite directory. No previous runs are bundled. Sampling is not seeded, so scores vary between runs.
