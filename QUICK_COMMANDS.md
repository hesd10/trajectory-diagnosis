# Commands and data requirements

| Purpose | Command | External data |
|---|---|---|
| Formal aggregate/task tables, earlier human comparison, costs | `python -X utf8 reproduce.py` | None |
| Original score mapping, selection and fixed/active probe | `python -X utf8 reproduce_additional.py` | None |
| Tables and Figures 1–4 | `python -X utf8 reproduce_all.py` | None; install `requirements-offline.txt` |
| Pure REFLECT contracts and archived-source syntax | `python -X utf8 offline_contract_checks.py` | None; no live model calls |
| All archived entry locations and configuration plans | `python -X utf8 runtime_plan.py --entry all` | None; produces plans, not live runs |
| Original evidence, direct-VLA arrays and cost receipt checks | `python -X utf8 reproduce_all.py --with-evidence --packages /path/to/data_packages` | Separately archived evidence packages |
| Restore a case's original fixed inputs | `python -X utf8 release_data.py --packages /path/to/data_packages --group formal_inputs --case C001 --destination /path/to/restored_case` | Referenced formal-input package(s) |

Outputs are written to `results/`. Public evidence URLs remain pending; see DATA_ACCESS.md. The complete portable live runner is still pending; see MISSING_ITEMS.md.
