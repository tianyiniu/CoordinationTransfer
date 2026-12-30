# Final skills

One file per source model, method and task: `{model_id}/{method}/{model_id}_{method}_{task}.md`. `transfer_exps.py` gives the text to every agent exactly as written, so keep notes out of the skill files.

- Models: `q4`, `q9`, `q27`, `g2`, `g12`, `g31`, `oss20`, `oss120`
- Methods: `GeCos`, `SkillOPT`, `Trace2Skill`, `GEPA`
- Tasks: `hb` (hiddenbench), `an-c` (coloring), `an-m` (matching), `an-v` (vertex_cover), `cb` (calbench), `hi` (hanabi)

Status of each skill:

- **final**: the skill the method chose.
- **best on dev**: the method chose no skill, because none beat no skill on dev. This is the highest-scoring one.
- **best on search**: every edit was rejected before dev. This is the one that scored highest on the full search set.

GEPA skills use the same naming convention, for example `g12/GEPA/g12_GEPA_hb.md`. Run `bash gepa.sh g12 --export` to copy completed skills (`bash scripts/run_gepa.sh g12 --export` in the parent research workspace). When the empty skill wins, export uses the highest-scoring nonempty dev candidate if one exists. It skips failed or stale runs and preserves existing files with different text.

109 of 192 possible skills are available. The table below covers the first 54. The other 55 (from `g12`, `g31`, `oss120`, and Trace2Skill on `g2` and `oss20`) were learned on the other platform, and their status is not listed here.

| Skill | Status | Source run |
| --- | --- | --- |
| q4_GeCos_hb | final | search_q4_10x100_confirm_v2/hiddenbench, c5 |
| q4_GeCos_an-c | best on search | search_q4_10x100_confirm_v2/coloring, rejected edit 23 |
| q4_GeCos_an-m | final | search_q4_10x100_confirm_v2/matching, c3 |
| q4_GeCos_an-v | final | search_q4_10x100_confirm_v2/vertex_cover, c1 |
| q4_GeCos_cb | final | search_q4_10x100_15it/calbench, c4 |
| q4_GeCos_hi | best on dev | search_q4_10x100_15it/hanabi, c1 |
| q4_SkillOPT_hb | final | skillopt_scaled_q4_1000/hiddenbench, step 8 |
| q4_SkillOPT_an-c | final | skillopt_scaled_q4_1000/coloring, step 8 |
| q4_SkillOPT_an-m | final | skillopt_scaled_q4_1000/matching, step 8 |
| q4_SkillOPT_an-v | final | skillopt_scaled_q4_1000/vertex_cover, step 4 |
| q4_SkillOPT_cb | final | skillopt_scaled_q4_1000/calbench, step 4 |
| q9_GeCos_hb | final | search_q9_5x60_15it/hiddenbench, c2 |
| q9_GeCos_an-c | best on search | search_q9_10x100_confirm_v2/coloring, rejected edit 14 |
| q9_GeCos_an-m | final | search_q9_10x100_confirm_v2/matching, c1 |
| q9_GeCos_an-v | final | search_q9_10x100_confirm_v2/vertex_cover, c5 |
| q9_GeCos_cb | final | search_q9_10x100_15it/calbench, c1 |
| q9_GeCos_hi | final | search_q9_10x100_15it/hanabi, c2 |
| q9_SkillOPT_hb | final | skillopt_scaled/hiddenbench, step 4 |
| q9_SkillOPT_an-c | best on dev | skillopt_scaled_graphs/coloring, step 6 |
| q9_SkillOPT_an-m | final | skillopt_scaled/matching, step 7 |
| q9_SkillOPT_an-v | final | skillopt_scaled_graphs/vertex_cover, step 6 |
| q9_SkillOPT_cb | final | skillopt_scaled_q9_1000/calbench, step 4 |
| q9_SkillOPT_hi | final | skillopt_scaled_q9_1000/hanabi, step 7 |
| q27_GeCos_hb | final | search_q27_15it/hiddenbench, c4 |
| g2_GeCos_hb | final | search_g2_5x60_15it/hiddenbench, c3 |
| g2_GeCos_an-c | final | search_g2_5x60_15it/coloring, c3 |
| g2_GeCos_an-m | best on search | search_g2_5x60_15it/matching, rejected edit 1 |
| g2_GeCos_an-v | final | search_g2_5x60_15it/vertex_cover, c4 |
| g2_GeCos_cb | final | search_g2_10x100_15it/calbench, c1 |
| g2_GeCos_hi | final | search_g2_10x100_15it/hanabi, c4 |
| g2_SkillOPT_hb | final | skillopt_scaled_g2_1000/hiddenbench, step 6 |
| g2_SkillOPT_an-c | best on dev | skillopt_scaled_g2_1000/coloring, step 6 |
| g2_SkillOPT_an-m | best on dev | skillopt_scaled_g2_1000/matching, step 2 |
| g2_SkillOPT_an-v | final | skillopt_scaled_g2_1000/vertex_cover, step 2 |
| g2_SkillOPT_cb | final | skillopt_scaled_g2_1000/calbench, step 3 |
| g2_SkillOPT_hi | final | skillopt_scaled_g2_1000/hanabi, step 7 |
| g12_GeCos_hb | final | search_g12_15it/hiddenbench, c5 |
| g12_GeCos_an-c | final | search_g12_15it/coloring, c3 |
| g12_GeCos_an-m | final | search_g12_15it/matching, c1 |
| g12_GeCos_an-v | final | search_g12_15it/vertex_cover, c4 |
| g12_GeCos_cb | final | search_g12_15it/calbench, c2 |
| g12_GeCos_hi | final | search_g12_15it/hanabi, c1 |
| oss20_GeCos_hb | final | search_oss20_15it_7479/hiddenbench, c2 |
| oss20_GeCos_an-c | final | search_oss20_15it/coloring, c1 |
| oss20_GeCos_an-m | best on dev | search_oss20_15it/matching, c1 |
| oss20_GeCos_an-v | final | search_oss20_15it/vertex_cover, c1 |
| oss20_GeCos_cb | final | search_oss20_15it/calbench, c2 |
| oss20_GeCos_hi | best on search | search_oss20_15it/hanabi, rejected edit 3 |
| oss20_SkillOPT_hb | final | skillopt_scaled_oss20_1000/hiddenbench, step 7 |
| oss20_SkillOPT_an-c | final | skillopt_scaled_oss20_1000/coloring, step 8 |
| oss20_SkillOPT_an-m | final | skillopt_scaled_oss20_1000/matching, step 8 |
| oss20_SkillOPT_an-v | final | skillopt_scaled_oss20_1000/vertex_cover, step 6 |
| oss20_SkillOPT_cb | final | skillopt_scaled_oss20_1000/calbench, step 1 |
| oss20_SkillOPT_hi | final | skillopt_scaled_oss20_1000/hanabi, step 6 |
