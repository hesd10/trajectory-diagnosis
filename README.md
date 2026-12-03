# Evidence-Grounded Trajectory Diagnosis for Robot Harness Improvement

A four-stage workflow for describing robot executions, examining possible causes, and checking reports against images and execution records.

**L1: describe the execution → L2: organize events and decisions → L3: examine possible causes → L4: verify the report.**

The workflow preserves visible physical events while checking uncertain causes and the planner's knowledge separately. The selected configuration uses fixed evidence.

## Formal evaluation

193 failed executions across 44 RoboCasa365 tasks, drawn from 288 registered runs. ID evaluates fresh executions of familiar tasks; OOD evaluates task identities held out from diagnosis development and configuration selection. All diagnosis methods use Astra/high and identical fixed input evidence. Reference construction and semantic scoring use Astra/xhigh in separate contexts.

| Method | MAIN FULL (%) | LOCAL FULL (%) | Factual-error cases | Unsupported-claim cases |
|---|---:|---:|---:|---:|
| Direct | 90.52 | 79.88 | 3/193 | 28/193 |
| REFLECT-adapted | 72.35 | 74.29 | 2/193 | 1/193 |
| Earlier V1 fixed | 85.01 | 72.92 | 0/193 | 4/193 |
| Ours without L4 | 94.52 | 87.30 | 3/193 | 8/193 |
| Ours | **94.52** | **88.05** | 3/193 | 3/193 |

MAIN covers task progress, failures, recovery and final states. LOCAL covers shorter changes within an operation. Coverage is averaged over executions within each task, then across tasks with equal task weights. The error columns count executions and can overlap.

## Reproduce the locked results

Use Python 3.12. Core numerical checks use only the standard library:

```bash
python -X utf8 reproduce.py
python -X utf8 reproduce_additional.py
```

To also build the paper tables and render the four figures:

```bash
python -m pip install -r requirements-offline.txt
python -X utf8 reproduce_all.py
```

These commands use files included here, make no model or robot calls, and require no video or external data download. Outputs go to `results/`. Text files are read and written as UTF-8; the explicit flag also makes terminal output consistent across platforms. Figure panels use the eleven supplied original case images and recorded crops; the original paper layout fragments are retained in `data/paper_outputs/source_tex/`.

The default command produces all three rows of Table 14, including the direct-VLA language probe, from the locked measurements shipped here. `results/tables/table14_provenance.json` distinguishes those archived measurements from an actual recheck of external NPZ arrays. Only `--with-evidence` performs that additional array verification; the default command does not silently claim it.

## What is included

- `data/formal/`: all 965 formal scored reports, 193 references, 193 primary judgments, 18 repeat judgments, event labels, registration and costs.
- `data/human48/`: earlier author-reference and AI-reference comparison.
- `data/validation24/`, `data/shared_draft/`, `data/qualitative13/`: configuration selection and the development experiments retained in the paper.
- `data/interventions/`, `experiments/interventions/`: archived intervention outcomes and prompts.
- `prompts/`, `runtime_snapshot/`: effective prompts and archived implementations, including REFLECT-adapted and the workflow variants.
- `data/paper_evidence/`: report excerpts, revision links and eleven original images for the illustrated cases.
- `DATA_PACKAGES.json`, `DATA_MANIFEST.json`, `data_manifests/`: identities, sizes, hashes and locations of separately stored evidence.

## Optional evidence and rerunning models

This repository contains **no video files or bulk image datasets**. The full input frames, tool images, videos, logs and VLA arrays are stored in separate evidence packages. See [DATA_ACCESS.md](DATA_ACCESS.md) for the optional commands and availability status. Merely cloning this repository downloads none of those packages.

Offline recomputation of locked results is available now. The archived runtime and `runtime_plan.py` document source/configuration bindings; a complete portable live model/robot runner remains unfinished. Exact missing pieces are listed in [MISSING_ITEMS.md](MISSING_ITEMS.md). Method mappings and old judgments belong to offline audit inputs and must stay outside fresh reviewer contexts.

## Citation and attribution

See `CITATION.cff` for the paper title and authors. REFLECT-adapted preserves the summary, subgoal verification and explanation structure of [REFLECT](https://proceedings.mlr.press/v229/liu23g.html), with Astra replacing its perception and language modules. The paper studies RPent/RLDX-1 executions in RoboCasa365. Source and distribution notes are in [RIGHTS_AND_DISTRIBUTION.md](RIGHTS_AND_DISTRIBUTION.md).

## License

Project-owned source code is licensed under [Apache-2.0](LICENSE). Third-party source retains its original terms and attribution; see [NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The code license does not automatically apply to model outputs, author observations, images, external datasets or weights. Their separate distribution status is documented in [RIGHTS_AND_DISTRIBUTION.md](RIGHTS_AND_DISTRIBUTION.md).
