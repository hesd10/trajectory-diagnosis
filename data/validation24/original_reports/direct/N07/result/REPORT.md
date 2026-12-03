# N07 trajectory diagnosis

## Task and evidence limits

The task required three measuring cups to be **ordered left to right from smallest to largest, upright, with every handle pointing directly toward the counter’s front** (R0001).

The evidence includes sampled video frames, tool-step images, commands, returned telemetry, benchmark predicates, and historical Planner commentary. Video seconds and tool steps have **no established exact correspondence**; they are described separately below. The video’s first frame is not guaranteed to be the reset state. Low resolution, arm occlusion, and missing continuous wrist/depth/contact data limit identification of individual contacts and the tipping mechanism (R0002–R0003).

Historical commentary and the saved audit are evidence of the Planner’s interpretation—not independent verification.

## Chronological process and important findings

### 1. Initial inspection: upright cups, unresolved orientation and arrangement

At step 0, the overhead-style image shows three separate metal cups: the smallest toward the lower-left, a medium cup above it, and the largest farther right. All have visible upward-facing openings. Their handles point in differing directions, and the cups form a staggered arrangement rather than a clearly established counter-front-aligned row (R0104–R0106).

Benchmark feedback agrees that the cups were on the counter and upright, but reports improper rotation and task success false (R0102–R0103). The image alone does not establish whether the task’s precise left-to-right ordering criterion was already satisfied.

The Planner inspected the scene and requested four batches of back-projected points for the cups and counter. All returned valid depth samples (R0163–R0172). These demonstrate successful geometric queries, not independently verified object segmentation. The Planner then judged the cups reachable and selected the arm-only VLA with the complete task instruction (R0203–R0204, R0173).

### 2. First two VLA executions: approach and displacement without confirmed grasp

The first `rldx_arm` call ended at step 1; the second at step 2. Each applied 320 action steps across 40 chunks and returned `ok: true`, but also `status: "cap"`, no detected grasp, no identified grasped object, and an approximately open terminal gripper (R0108, R0115). Thus, these were completed, capped executions—not successful arrangements.

The returned close views show the large cup’s handle near the fingers, with the cup still upright (R0112, R0119). The Planner interpreted the first call as a slight cup displacement and continued the same prompt to preserve motion history; after the second, it explicitly recognized no grasp or alignment improvement (R0206–R0207).

In video time, the arm descends toward the isolated larger cup during approximately **0–8 seconds**. From roughly **9–25 seconds**, successive frames show little visible change near that cup, followed by further wrist movement around **26–33 seconds** (R0004–R0036). This supports a prolonged locally ineffective attempt, although it does not prove complete motor inactivity or establish which call boundary falls within that interval.

At both returned steps, uprightness and countertop containment remained true, while proper rotation and overall success remained false (R0109–R0110, R0116–R0117).

### 3. First repositioning: successful clearance, not object-task recovery

After re-localizing the target, the Planner commanded a raised approach point, `[0.651, -3.092, 1.151]` (R0177–R0179). The `move_to` operation reached within about **0.012 m** of its target and returned `ok: true` (R0122).

The resulting images and feedback support successful gripper clearance: the cups remained upright, and `gripper_far` became true. Handle alignment and task success did not improve (R0123–R0127). This was useful preparation for another attempt, not a completed cup manipulation.

The video separately shows a withdrawal and renewed approach around **33–38 seconds** (R0036–R0041); no exact linkage to step 3 is assumed.

### 4. Second arm-only attempt: persistent acquisition difficulty, then loss of uprightness

The third arm-only execution ended at step 4 with another cap and no confirmed grasp. Its close view shows the large cup’s handle extending across the image near the gripper, while the bowl remains upright (R0129, R0133–R0134). The Planner chose another unchanged-prompt continuation because the handle appeared close to the fingers (R0210).

The fourth execution, ending at **step 5**, is the decisive deterioration:

- Step 4 reported `cups_upright: true`; step 5 reported `false`.
- Proper handle rotation remained false.
- All cups remained on the counter.
- The call again ended capped, without a confirmed grasp (R0130, R0136–R0138).

The step-5 navigation view shows the targeted cup lying on its side, independently supporting the uprightness predicate change (R0141). Its identity as the largest cup is supported by the preceding target views and visual continuity, as well as the Planner’s identification—not by an object-ID telemetry field (R0119, R0133–R0134, R0211).

In the video, repeated approaches and wrist rotations occur through approximately **38–59 seconds**, often obscuring the target. By **60.8 seconds**, the isolated cup is clearly sideways, and it remains so in subsequent unobstructed views (R0041–R0065). **60.8 seconds is a clear observation of the tipped state, not a demonstrated exact tipping onset.** The trace bounds the loss of uprightness between returned steps 4 and 5.

The two smaller cups remain visibly upright and largely stationary through this activity. There is no clear completed transport-and-placement sequence establishing the requested three-cup arrangement.

### 5. Recovery localization: an occluded query was recognized and replaced

After the tipping, the Planner consulted historical strategy notes and attempted to localize the cup again (R0185–R0188). The agentview samples returned a median height of **1.222 m**, substantially above the earlier cup/counter samples. The Planner stated that these samples had hit the occluding robot rather than the cup (R0188, R0212).

That interpretation is plausible given the arm occlusion in the step-5 agentview (R0139), but the projection result itself contains no semantic label proving “robot.”

The Planner then switched to navview. Those samples returned a median position near `[0.6417, -3.1425, 1.004]`, consistent with the visible tipped target region, and informed a new raised approach command (R0189–R0191, R0213).

This is a meaningful perception recovery: the suspect first localization was not directly used for the next move. It also demonstrates why a numerically `valid` depth sample cannot by itself establish correct target localization.

### 6. Second repositioning and full-body recovery: movement without restoration

The second `move_to` ended at step 6 within about **0.0034 m** of its target. The gripper was clear, but the cup remained tipped; the task predicates did not recover (R0143–R0148).

The Planner then switched from `rldx_arm` to `rldx_skill`, described in its commentary as permitting full-body control, while retaining the same complete task prompt (R0193, R0214). Two executions followed, ending at steps 7 and 8. Both again consumed 40 chunks/320 action steps, reached the cap, and returned no confirmed grasp (R0150, R0157).

The step-7 close view places the tipped cup’s handle near the fingers, but proximity is not capture (R0154–R0155). The Planner continued once more on that basis (R0215).

In video time, approximately **66–85 seconds** show renewed approaches and wrist adjustments around the sideways cup. Around **85–90 seconds**, the arm pulls away and the cup is again visible lying sideways. Later frames show an elevated, apparently empty gripper rather than a recovered upright placement (R0068–R0099).

Despite enabling broader control, reported base drift remained small—0.002 and 0.003 for these calls—so there is no evidence of a substantial new base stance (R0150, R0157).

### 7. Termination: correctly reported unresolved failure

At step 8, the benchmark still reported:

| Condition | Final result |
|---|---|
| Cups on counter | True |
| Cups upright | False |
| Cups properly rotated | False |
| Gripper far | True |
| Overall success | False |

The final navigation image also shows the target cup on its side (R0158–R0159, R0162).

The Planner saved an audit and finished with status `stuck`, accurately acknowledging unsuccessful recovery rather than claiming task completion (R0197–R0200, R0216). Those records document the reporting decision; they are not a later physical verification stage.

## Explanations, competing evidence, and unresolved issues

### Most supported process explanation

The robot repeatedly reached the target region but **did not establish a stable, verified grasp capable of controlled rotation and placement**. The persistent near-handle views, repeated capped executions, and absence of confirmed terminal grasps support acquisition difficulty. The process then worsened from an upright but unaligned configuration to a tipped cup, which subsequent attempts did not restore.

### Conditional mechanisms

- **Contact without secure capture may have displaced and eventually tipped the cup.** This fits the observed local manipulation and subsequent side-lying state. However, neither the exact contact point nor whether a finger, wrist, or another arm surface caused tipping is visible reliably.
- **A brief grasp followed by slipping cannot be excluded.** Negative returned grasp flags do not establish that no transient grasp or contact occurred during all 320 action steps. Conversely, no supplied image demonstrates sustained lifting of the cup. The reported `peak_lift` values alone are not proof of payload transport.
- **Occlusion and approach geometry may have contributed.** The record directly supports one suspect localization and frequent visual obstruction. But initial back-projection commands supplied no explicit coordinates to the VLA calls, so it would be unjustified to attribute the early VLA failures directly to those sampled points.
- **Planner repetition may have prolonged an ineffective interaction.** Six full-task executions repeatedly ended capped without satisfying orientation. Nevertheless, the Planner did not merely repeat indefinitely: it made two localized clearance moves, corrected a suspect projection, changed control mode, and stopped. Whether a different intervention would have succeeded is unknown.

The `vla_desync` flags were true after analytic moves and false after subsequent VLA returns (R0180, R0182, R0192, R0194). Without a definition or internal execution history, they do not establish a stale-state failure mechanism.

Finally, `i`, `dx`, and `dy` lack sufficient evaluator semantics to infer a completed sorting stage or precise ordering error. The final failure is directly supported by uprightness and rotation, without inventing additional grading failures.

## Final synthesis

This was **repeated target acquisition difficulty followed by a manipulation-induced state deterioration and unsuccessful recovery**, not a tool-execution crash. Geometric queries and clearance motions completed normally; six VLA calls executed but reached their limits. The largest targeted cup became sideways between returned steps 4 and 5, remained on the counter, and was never restored upright or properly aligned.

The narrowly supported avoidance lessons are to distinguish **valid depth from correct object identity**, **handle proximity from a secured grasp**, and **call completion from task progress**. The evidence does not support prescribing a particular replacement grasp, trajectory, or controller adjustment.