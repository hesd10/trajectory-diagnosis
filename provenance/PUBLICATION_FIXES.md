# Publication fixes, 2026-12-03

Base archive: `Trajectory_Diagnosis_GitHub_NoVideo.zip`, SHA256
`9ff3c05f1330f4b466fd663de4e476c77da0e60f158ceb47f749d5902abc29da`.
The archive itself is unchanged. Edits are confined to the extracted GitHub working tree. No new archive is produced and nothing is uploaded in this step.

1. `reproduce.py` and `reproduce_additional.py` now specify UTF-8 for text reads and writes. README commands also specify `-X utf8`. A local run with `PYTHONUTF8=0` checks that the scripts no longer depend on the Windows system text encoding.
2. `locked_probe.py` reads hash-checked, already shipped probe measurements. Default table generation includes the third Table 14 row without accessing external NPZ files. `table14_provenance.json` explicitly distinguishes historical measurements from external-array verification during the current run. `--with-evidence` independently checks the original arrays and compares them with the locked measurements.
3. Probe arm attribution follows the actual language receipts. Pair order is full/subtask, subtask/full, subtask/full, full/subtask. The old even/odd unit assumption was incorrect for the middle two pairs. Both arms have zero completed requested placements, so the published result remains 0/4 versus 0/4. No model output or task outcome is changed. A synthetic positive-placement fixture checks that success is attributed to the actual arm, not to parity.
4. Project-owned source code is Apache-2.0 by the project owner's selection on 2026-12-03. LICENSE is the unmodified official text, with retrieval source/hash recorded in LICENSE_SOURCE.json. NOTICE and THIRD_PARTY_NOTICES.md retain upstream attribution. Experimental media, model outputs and third-party materials are not automatically relicensed.
5. README paths and data-availability wording are corrected. The three prior clean-acceptance logs are explicitly retained by `.gitignore` so a later Git commit does not break their recorded references. Generated results, bytecode, videos and bulk packages remain excluded.

The five targeted tests cover locked result loading, reversed pair order, source tampering, unrecognized language, missing placement records and explicit UTF-8 text I/O. A first test assertion incorrectly rejected the UTF-8 BOM-aware codec (`utf-8-sig`); the assertion was corrected to accept both UTF-8 variants. This was a test issue, not a change to data or interpretation.

All 1,574 source-manifest local materials and the archived scientific directories are checked against the base ZIP. Model calls, robot calls, new diagnoses and new semantic judgments: zero. Current command results and checksums are in PACKAGE_VERIFICATION.json and SHA256SUMS.txt. The historical acceptance records remain intact.
