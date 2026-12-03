# N22 trajectory diagnosis

## Task and evidence limits

The task was to move the bun onto the dining-table plate, place the condiment bottle beside it, then retrieve the sausage from the fridge and put it on the same plate (R0001).

The evidence supports **substantial initial progress, followed by loss of the sausage placement during the condiment-placement phase and unsuccessful recovery**. This was not a failure to retrieve the sausage initially.

The supplied video frames cover approximately 193 seconds at low resolution; tool states cover steps 0–13. Their exact correspondence is unknown, so video times and tool steps below are separate references, not an asserted synchronization (R0002–R0003). Continuous depth, contact forces and complete object trajectories are unavailable. Historical Planner statements are treated as interpretations; the saved report and `finish` response are not independent verification.

## Chronological process and important findings

### 1. Initial localization and successful bun transfer

Initially, the bun rests on a small blue-rimmed dish on the kitchen counter, while the condiment bottle stands in an already-open upper cabinet. That source dish is distinct from the destination plate on the dining table (R0004, 0.0 s; R0104–R0106, step 0). Initial grading reports the destination plate on the table, with neither food placement nor condiment placement satisfied (R0102).

The Planner inspected the scene, requested back-projections and read a historical policy-memory file before delegating the complete task to `rldx_skill` (R0198–R0206). The sampled coordinates supported its bun-localization estimate, but the back-projection output itself did not establish object identity (R0201; Planner interpretation R0247).

The video then shows a coherent pickup and transport:

- The gripper approaches and lifts the bun from the source dish around **2–8 s**.
- It carries the bun around the island toward the destination during approximately **10–26 s**.
- It lowers and releases the bun onto the dining-table plate around **28–34 s** (R0005–R0021).

Tool feedback agrees: step 1 reports a held `hotdog_bun`; step 2 reports an open, no-longer-holding gripper and `bun_on_plate: true` (R0108–R0116). The Planner’s decision to continue after the first capped call therefore followed genuine progress, rather than merely assuming `ok: true` meant completion (R0248).

### 2. The skill retrieves the sausage before the condiment

After the bun placement, the Planner said it would continue to collect the condiment, but the next skill execution went to the fridge instead (R0249–R0251). Thus the **executed order was bun → sausage → condiment**, not the requested bun → condiment → sausage order. The unchanged full-task prompt does not show an explicit Planner decision to reorder those subtasks.

The video shows the robot approaching the fridge around **39–45 s**, opening its doors over approximately **47–57 s**, then reaching toward the sausage on a shelf (R0023–R0035). Step-3 imagery confirms an opened door; step-4 imagery clearly identifies the sausage still inside the fridge (R0125–R0134). Although those calls ended without a detected object grasp, they produced fixture-access progress, so terminal no-grasp flags alone would not characterize them as wholly unsuccessful.

The Planner localized the sausage using wrist-camera back-projection and continued the same skill (R0216–R0218; R0252–R0253). Around **65–77 s**, the video shows pickup, transport back to the table and placement near the bun (R0036–R0042). Step 5 reports a detected sausage grasp during the call, no held object at its end, and `sausage_on_plate: true` (R0136–R0137).

**An early placement-quality concern is visible:** during this placement, the bun changes orientation and comes to project across the near/right plate rim, while the sausage lies near that rim rather than centrally on the plate (R0040–R0043, approximately 73–79 s). This is not yet a graded failure: both food predicates are true at steps 5–7. It does, however, show that predicate satisfaction did not imply a generously separated, central arrangement.

### 3. Condiment retrieval and transport succeed

The robot returns to the original upper cabinet, reaches inside and removes the bottle around **83–97 s** (R0045–R0052). Step 6 reports `grasp_obj: "condiment"`, contact and a held object; the accompanying images show the bottle at the gripper and its source cabinet empty (R0143, R0146–R0148).

It then carries the bottle around the island and approaches the loaded plate around **99–112 s** (R0053–R0059). At step 7:

- Bun and sausage placement remain true.
- `condiment_near_plate` becomes true.
- `condiment_on_table` remains false.
- The bottle is still reported held (R0150–R0151).

The delivered images likewise show the bottle next to the plate, with the sausage and bun crowded near the same side (R0153–R0155). Continuing to complete release was therefore warranted; this was not a state where only gripper withdrawal remained.

### 4. Critical regression during bottle placement and nearby manipulation

The strongest failure localization is the **transition from tool step 7 to step 8**. During that single `rldx_skill` invocation:

- The condiment becomes both near the plate and on the table.
- The gripper ends released and far from the objects.
- `sausage_on_plate` changes from **true to false**.
- Bun placement and plate-on-table remain true (R0150–R0159; call R0224).

The video supplies a corresponding physical concern around **113–122 s**, without proving exact alignment to that call. The bottle, gripper and arm enter the crowded area beside the food. The sausage’s apparent orientation changes, and portions of the interaction are obscured by the robot. By about 120 s the bottle is visibly standing beside the plate; at 121.85 s a brown elongated object consistent with the sausage appears steeply oriented near the gripper and plate edge (R0060–R0064).

These observations support **disturbance of the previously placed sausage during the local placement/manipulation sequence**. They do not establish whether the bottle, fingers, wrist, bun or another contact caused it. Nor do they establish a fall to the floor or the sausage’s final resting place.

The robot subsequently leaves the table (R0065–R0067, approximately 124–128 s). The Planner explicitly notices the predicate regression and continues the full-task skill to resolve it (R0257). This was therefore not an unnoticed failure at the next decision boundary, although the supplied offline video should not be assumed to have been available to the Planner.

### 5. Recovery moves to an unrelated cabinet, then back to the fridge

The next two full-task calls do not restore sausage placement and report no detected object grasp (R0164–R0173, steps 9–10). Video shows navigation to a cabinet above the coffee machine, opening it and reaching into its visibly empty compartment around **134–156 s** (R0070–R0081). This is a real fixture interaction, but no evidence connects that cabinet to the displaced sausage.

The Planner recognized the lack of task progress and attempted a bounded change of stance (R0258–R0261):

1. A floor-height map query returned no clusters (R0230–R0231). That result does **not** demonstrate free space; the Planner interpreted the floor as occluded.
2. A backward-and-turn `move_base` command produced approximately **9.5 cm of planar displacement**, with task predicates unchanged (R0178–R0179).
3. A subsequent height-filtered map query returned geometry clusters, but no identified sausage location (R0234–R0235).

The manual adjustment was tool step 11, **after** the sausage regression. It therefore cannot explain the original loss of placement. Its successful execution also did not constitute successful recovery.

The Planner then initiated what it described as a fresh full-task attempt (R0261–R0262). The next calls navigated back to the open fridge and reached into it without detecting a grasp or restoring the missing predicate (R0185–R0194). Video shows this return and continued reaching around **171–193 s**, with no sausage visible in the exposed fridge shelves (R0088–R0099). The final delivered views support that local observation, not a claim that every possible fridge location was exhaustively inspected (R0195–R0197).

The Planner stopped and reported `stuck` (R0240–R0243; R0264).

## Explanations, competing evidence and unresolved issues

### Likely local disturbance, but no verified contact mechanism

A contact-induced displacement is plausible because the food was near the plate rim before the bottle arrived, the bottle-placement motion occupied that same area, and the sausage’s image orientation changed during the interaction (R0155; R0060–R0064). The predicate regression brackets the event to the step-8 execution interval.

Competing explanations remain:

- **Marginal placement or settling:** the sausage may have shifted from a precarious support arrangement without a decisive direct strike.
- **Brief unintended manipulation:** the nearby gripper motion may have pushed, lifted or caught it, but the images do not resolve that contact.
- **Predicate-boundary crossing:** a small change in pose or support could invalidate `sausage_on_plate` without a dramatic fall.

A purely momentary grading fluctuation is less persuasive because the predicate stays false through step 13, but the exact predicate implementation and object poses are unavailable. No specific floor location or recoverable pose can be inferred.

### Recovery did not re-establish the target’s location

The recovery behavior is consistent with the skill reverting to fixture-oriented actions rather than locating the already-retrieved, now-displaced sausage: it visits a different cabinet and then the original fridge (R0070–R0099). This could reflect task-phase confusion, insufficient visual grounding or a default retrieval routine. Internal policy state is unavailable, so none is a verified mechanism.

The Planner recognized both the regression and later stagnation, yet the recorded recovery requests continued to use the unchanged full-task prompt. The geometry queries did not locate the sausage. There is no evidence of a dedicated reinspection of the plate area after departure.

### Tool execution and task grading are distinct

All 12 skill calls returned `ok: true` with `status: "cap"`, 40 chunks and 320 applied steps—not a declaration of task completion (R0108–R0192). Likewise, `grasp_detected: true` sometimes coexists with `grasped: false`; detection during a call should not be mistaken for a retained grasp at its endpoint.

The benchmark never reports overall success. The final state has bun-on-plate, plate-on-table, both condiment conditions and gripper separation true, but sausage-on-plate false (R0193–R0194). The final report accurately reflects that state; it adds no independent physical verification.

## Final synthesis

This run successfully transferred the bun, opened the fridge, retrieved and initially placed the sausage, and placed the condiment beside the plate. Its decisive failure was **loss of an already-satisfied sausage placement during the subsequent condiment-placement interval**. Recovery then consumed further motion at a cabinet and the empty-looking fridge without finding or replacing the displaced sausage.

The narrowly supported avoidance lesson is to preserve and recheck existing placements when approaching a crowded plate. Once that placement regressed, re-establishing the sausage’s location would have been better grounded than further original-source searches. The evidence does not justify a particular corrective grasp, motion offset or guaranteed recovery procedure.