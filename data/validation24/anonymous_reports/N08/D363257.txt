# N08 trajectory diagnosis

## Task and evidence limits

The task required three measuring cups to be arranged **smallest to largest from left to right**, upright, with every handle pointing directly toward the counter’s front (R0001).

The evidence includes tool-step states and images, tool results, historical Planner commentary, and sampled frames from a 209.15-second agent-view recording. Video seconds and tool steps have **no established exact correspondence**; video frame zero is not guaranteed to be the reset state (R0002–R0003). Accordingly, the chronology below uses tool steps for state transitions and video seconds for separately observable behavior.

The arm frequently obscures the cups. Without continuous wrist views, contact forces, or complete object poses, the evidence cannot establish the exact contact or release mechanism behind a tip. Planner statements are treated as interpretations, not independent confirmation.

## Chronological process and important findings

### 1. Initial inspection and localization: an upright but incomplete arrangement

At step 0, the three metal cups were on the counter beside the coffee machine. The close view shows upward-facing openings and diagonally directed handles, rather than a clearly completed front-facing arrangement (R0104–R0106). Benchmark feedback independently reports `cups_on_counter=true`, `cups_upright=true`, and `cups_rotated_properly=false`; overall success was false (R0102–R0103).

The Planner inspected the scene and requested three multi-pixel back-projections using agent and wrist views. All nine sampled points returned valid coordinates (R0205–R0212). It then judged the cups reachable and delegated the **entire task** to `rldx_arm` (R0250, R0213). Valid back-projections establish sampled surface locations, not necessarily cup centers, identities, or suitable grasp poses.

The initial exact size ordering is not conclusively established by these records. In particular, the meanings of the evaluator’s `i`, `dx`, and `dy` fields are not supplied.

### 2. Steps 1–4: manipulation occurs, but handle alignment remains unresolved

The first skill execution reported detecting a grasp of `measuring_cup_large`, but ended with `grasped=false` and no grasp contact. The cups remained graded upright and on the counter, with rotation still incorrect (R0108–R0110). This supports an interaction with the large cup, but the summary alone does not reconstruct its full pickup-and-placement trajectory.

The next executions focused on the small cup:

- **Step 2:** contact and a current grasp were reported for `measuring_cup_small` (R0115).
- **Step 3:** a small-cup grasp had been detected, but the execution ended without a current grasp. An upward-facing cup is visible in the close image; the aggregate upright check remained true (R0122–R0126).
- **Step 4:** the tool reported `grasped=true` and `held_apart=true`, yet `grasp_contact=false` (R0129). The close image shows a cup body sideways relative to the camera, but camera-relative appearance alone does not establish world-frame tipping (R0133). The upright check still passed (R0130).

Thus, there was genuine manipulation activity, not an entirely inactive run, but no recorded completion of the handle requirement. The Planner repeatedly chose to continue the same full-task skill, describing this as preserving manipulation history or avoiding interruption of placement (R0252–R0255). Those statements establish its rationale, not that internal skill memory was actually preserved.

Separately, video samples show repeated approaches, withdrawals, and returns around the cups over approximately **19.8–66.05 seconds**, rather than a clearly completed arrangement (R0013–R0034).

### 3. Steps 5–6: the first confirmed loss of uprightness persists

**Step 5 is the first sampled tool endpoint where `cups_upright` becomes false**, after passing at step 4 (R0130, R0137). Its close and wider images show the small, left-side cup lying on its cylindrical side while the other two cups remain open-side-up (R0140–R0141). The tool again identified the small cup in its grasp summary but ended ungrasped with an open gripper (R0136).

The Planner explicitly recognized the tipped small cup and continued the full-task skill as a recovery attempt (R0256). At step 6, the small cup remained sideways; uprightness and rotation were still failing (R0144, R0148). The tool reported a detected small-cup grasp but no current grasp or contact (R0143).

This locates the **first confirmed endpoint deterioration between steps 4 and 5**, not the exact instant of tipping. Video frames around **79.25–103.45 seconds** also show the left cup’s side-on silhouette during repeated arm movements, without revealing a definitive tipping contact (R0040–R0051).

### 4. Steps 7–8: successful large-cup handling does not recover the small cup

At step 7, the tool reported contact, a current grasp, and separation for the large cup (R0150). The close image places the large cup immediately in front of the gripper, supporting active handling (R0154). At this endpoint, `cups_on_counter=false` (R0151).

That temporary counter-membership failure is consistent with a cup being held above the surface; it is **not evidence that a cup fell off the counter**.

At step 8, the large cup was no longer reported held, and the all-on-counter check returned to true. Its changed position is visible in the wider scene, but the small cup remained tipped and handle alignment remained incomplete (R0157–R0162). This was a partial recovery of counter placement, not recovery of the overall task.

### 5. Steps 9–10: manipulation stalls despite continued motion

Both executions reported `grasp_detected=false`, `grasped=false`, and no grasp object (R0164, R0171). Images still show the small cup sideways and the other cups displaced toward the right-hand area of the scene; neither uprightness nor rotation recovered (R0165, R0169, R0172, R0176).

The absence of a detected grasp does not imply no object contact or movement: evaluator offsets changed across these calls. Non-grasp contact, settling, or detector limitations remain possible explanations.

The Planner noticed the two no-grasp executions and changed strategy (R0260–R0261).

### 6. Step 11: the manual hover succeeds geometrically, but does not repair a cup

The Planner re-localized what it identified as the tipped small cup. Back-projection returned a median position of approximately **(0.4195, −3.3111, 0.9733)** (R0233–R0234). It commanded a hover about 15 cm higher, at **(0.420, −3.311, 1.123)** (R0262, R0235).

`move_to` reached within approximately **5.3 mm** of that target (R0178). The close image clearly shows the tipped cup (R0182), but task-progress fields were unchanged (R0179).

This distinguishes two outcomes:

- **Tool-level success:** the requested end-effector position was reached.
- **Task-level outcome:** no cup was restored upright or correctly aligned by the hover itself.

### 7. Steps 12–14: restaging fails to recover the task, and another cup tips

The first post-hover full-task execution again reported no detected grasp, and the failed uprightness and rotation checks persisted (R0185–R0190).

At step 13, the tool identified `measuring_cup_medium` as a detected grasp object but ended without contact or a current grasp (R0192). Images show an additional cup lying sideways beside the larger cup, while the small cup remains sideways farther left (R0196–R0197). This supports the Planner’s observation that the medium cup had also ended tipped (R0265), though it does not establish the exact release or collision that caused it.

Step 14 again reported medium-cup grasp detection without a held object at completion. Final images retain the tipped cups and an irregular arrangement near the sink-side area (R0199, R0203–R0204). Video samples near **204.7–209.1 seconds** likewise show a late changed cup configuration, partly obscured by the arm; they do not independently verify recovery (R0097–R0099).

Final grading was:

- Cups on counter: **true**
- Cups upright: **false**
- Handles properly rotated: **false**
- Overall success: **false**  
  (R0200–R0201)

The Planner recorded the run and finished with `status="stuck"` (R0243–R0246). That termination was a reporting decision, not an additional physical verification.

## Explanations, competing evidence, and unresolved issues

### Manipulation instability is supported; its mechanism is not

The small cup’s loss of uprightness follows repeated small-cup handling, and the later second tip accompanies medium-cup handling. This is consistent with unstable placement, unintended rotation, release before adequate support, or contact during withdrawal. However, none of those mechanisms is directly established. A subsequent nudge rather than the release itself could also have caused either tip.

The evidence therefore supports **failure to preserve or restore upright placement during manipulation**, not a specific force, friction, or gripper-control defect.

### Repetition did not produce reliable recovery

Across the run, the Planner issued **13 full-task `rldx_arm` calls**, with one intervening manual hover. Each skill execution reported `ok=true`, `status="cap"`, 40 chunks, and 320 applied action steps (R0108–R0171, R0185–R0199). These are capped executions, not successful task completions.

Repeated whole-task delegation plausibly allowed continued interaction without resolving the tipped small cup. Nevertheless, the large-cup grasp and repositioning at steps 7–8 are counterevidence to total skill incapacity. The record shows inconsistent progress, not uniformly ineffective motion.

Individual within-call actions are unavailable. It would be unjustified to reconstruct a hidden subgoal plan or claim that every repeated reach was a separate Planner decision.

### Detection and synchronization fields require caution

`grasp_detected=true` often coexists with `grasped=false`; this may distinguish an event during a call from its endpoint state. Step 4’s `grasped=true` without contact also warns against treating any single field as definitive physical proof (R0129).

Similarly, nonzero `peak_lift` appears even in no-grasp executions, so it cannot automatically be interpreted as a cup’s lift height (R0164, R0171).

Offline raw results contain `vla_desync=true` initially and after the manual move, but false after subsequent skill calls (R0206, R0236, R0238). Without defined semantics, these flags do not establish a synchronization fault or explain the earlier tipping.

## Final synthesis

The run began with upright cups and unresolved handle alignment. It achieved intermittent grasps and repositioning, but **lost small-cup uprightness by step 5**, failed to recover it through repeated full-task executions and one successful hover restage, and **left the medium cup tipped by step 13**. Handle alignment never passed at a recorded endpoint. The final all-on-counter result represents containment, not task completion.

The narrowly supported follow-up is to evaluate recovery against **cup posture and handle direction**, rather than call completion, motion, or grasp detection alone. The successful hover also shows that reaching a recovery start pose is insufficient evidence of recovery. This record does not justify prescribing a particular replacement grasp or claiming that a different control strategy would succeed.