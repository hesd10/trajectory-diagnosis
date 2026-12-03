# Recovery-only independent engineering recheck

reviewed_version / tested_version: 2026-11-02T08:10:59.172547+00:00

Scope: resume_e10.py only, with its existing frozen workflow / reviewer / isolation transport dependencies. No semantic judging, model calls, live thread RPC, robot action or old score inspection occurred in this recheck. Mocked RPC responses exercise the recovery guard paths. Original failed evidence was read only.

## Version

- `resume_e10.py`: SHA256 `b7fff8ee350a2c6a48e4f0eb1a1918acaa262929d57381a4edc9e7024a8905d2`
- `workflow.py`: SHA256 `4bd131bb97429a9ec8edce9faec3662766154facec0bbfab99296a3f8f73559e`
- `FREEZE_V3.json`: SHA256 `cf12d0bf75344c909beaaf6528bd04dc6ce228e979db5ba88fcb6e1e2907a4ff`
- `engineering_recovery_tests.py`: SHA256 `a996908339ec7398e8b4de56ac6005c19b1c46c1b4266067d701a84c7671496d`
- `ENGINEERING_RECOVERY_TEST_RESULTS.json`: SHA256 `aff838429b8b3118a4500deae9f7de9385b7deca24108bf46ef0ae3b62db6b3f`

Initial recovery source hash before local repair: 82d2198f4d41c1da35605fe6ef2eecfffc73c149d1c777059b179b77cc9d47e. workflow.py and FREEZE_V3.json hashes remain identical to the prior engineering review.

## Findings / repair / recheck

One confirmed finding, repaired: the successful completion path used bare undefined ROOT in both RECOVERY_RESULT_INDEX relative path expressions. This would raise NameError after saving the resumed score but before anonymous completion and recovery exit records. Both expressions now use w.ROOT. The final path expressions resolve for the real old/resume directories. No outstanding blocking finding in this bounded recovery change.

Read-only examination confirmed the original stored terminal is failed/serverOverloaded, PROCESS_EXIT.exited is true, its original RESULT_LOCK is intact and INCOMPLETE, current score input hashes match, and no accepted E10 score target existed when this recheck ran. The partial streamed output was not judged or accepted.

## tests_run / adversarial cases

Command: `python -B Reports/RoboCasa_KeyProcess_Development_20261102/engineering_recovery_tests.py`

15 named checks PASS:

- actual_failed_attempt_lock_input_and_frozen_version: PASS
- valid_resume_same_thread_only_no_fresh_context: PASS
- reject_active_thread: PASS
- reject_changed_latest_turn: PASS
- reject_latest_turn_not_failed: PASS
- reject_wrong_model: PASS
- reject_wrong_effort: PASS
- reject_forked_thread: PASS
- reject_changed_thread_id: PASS
- reject_unexpected_workspace: PASS
- reject_enabled_capability: PASS
- existing_output_prevents_transport_or_dispatch: PASS
- continuation_input_only_neutral_note_same_thread: PASS
- same_thread_cumulative_usage_replaces_not_adds: PASS
- completion_index_paths_resolve: PASS

The active/latest-turn checks reject before resume or turn dispatch. Model, effort, fork, thread identity, workspace and enabled capability tests reject before any turn dispatch. Existing OUT is rejected before transport initialization. The continuation turn retains the original thread ID/model/effort and substitutes exactly one neutral service-recovery note for the initial material; it adds no method map, grade feedback, reference edits or second judge. The prompt is compared with the old prompt, and current input hashes are compared with the old attempt.

Receipt test seeds the original same-thread cumulative total and processes a newer receipt through the actual inherited transport receive method: 100 becomes 125, not 225. Recovery code seeds the existing thread usage and records that the failed streaming turn final delta can remain unknown. This does not certify a separate delivery/report script, which is outside this recovery-only scope.

## remaining_risks / limitations

- Mocked guard tests do not establish the service will resume successfully or that runtime capability receipts will match. Those receipts and final terminal identity still require inspection after the one authorized continuation.
- Restoration of the existing dynamic tool uses the thread/resume service contract; no new dynamicTools payload is supplied. The existing original thread definition and case-local adapter remain authoritative.
- The local exclusive controller lock prevents managed duplicate dispatch. An unrelated client operating on the same remote thread between read/check and turn/start is outside this managed single-controller assumption.
- A resumed answer remains provisional AI output. Preserving prior decisions is an instruction, not proof of semantic invariance; no independent extra semantic review is introduced.
- Any second continuation is blocked by persistent OUT existence, including incomplete recovery. Manual deletion or bypass of that guard is outside this authorization.

Disposition: engineering-ready for at most one continuation of the confirmed failed E10 scoring thread, same gpt-6-astra/xhigh context and unchanged evidence/prompt. No fresh context, extra case, score feedback or robot execution is authorized by this report.
