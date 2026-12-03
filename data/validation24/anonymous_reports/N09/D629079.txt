# N09 trajectory diagnosis

## Task and evidence limits

The task was to transfer a potato and broccoli from the counter into the pan, evenly distributed and not overlapping (R0001).

The evidence supports **successful transfer into the pan, followed by unsuccessful arrangement recovery**. It does not establish the exact physical reason the arrangement failed grading.

The supplied images cover a 202.35-second recording and tool-step snapshots through step 17. Video time, tool steps and wall-clock time have no exact recorded correspondence; the chronology below uses them separately (R0002–R0003). Low resolution, occlusion, missing continuous depth/contact forces and absent grading implementation limit conclusions about contact, stacking and precise clearances. Historical Planner statements are evidence of its interpretation, not independent physical verification.

## Chronological process and important findings

### 1. Initial inspection and localization

An empty dark pan is visible on the stove’s front-left burner, with its handle pointing toward the stove front. The initial alternate view shows the potato on the right-hand counter; the broccoli is less clearly exposed (R0104–R0106, step 0; R0004, 0.0 s).

The Planner queried surface clusters and back-projected selected pixels before choosing the full-body task skill (R0228–R0235). These results supplied surface coordinates, not independently labeled object poses. Its claims that the potato was reachable and broccoli partly obscured were its own scene interpretation (R0290–R0292).

### 2. Productive potato transfer, then broccoli acquisition

The early images show the arm reaching toward the right counter, returning with the yellow-brown potato, and lowering it over the pan around **14.9–17.05 s**. By **19.15 s**, the potato remains in the pan while the gripper moves away (R0011–R0013).

At **step 1**, the skill reports contact and a grasp of `veg1`, with `grasped:true`; the close-up shows the potato above/in the pan region (R0108, R0111–R0113). Together, these support identifying `veg1` as the potato, although the feedback itself does not supply that semantic label. `all_in_pan` and task success remain false (R0109–R0110).

The Planner continued the identical full-task skill rather than interrupting this productive manipulation (R0294, R0238). At **step 2**, the potato is visibly resting in the pan and the green broccoli is held nearby. Feedback now identifies the grasped object as `veg2`, supporting its identification as broccoli (R0115, R0118–R0120). The video likewise shows the return toward the pan with broccoli around **31.95 s** (R0019).

These are normal advances toward the task, not failures merely because each skill call reached its execution cap.

### 3. Both objects placed, but arrangement not accepted; robot withdraws substantially

Around **34.05–36.2 s**, the gripper lowers the broccoli beside the potato. By **38.35 s**, both vegetables are visible inside the pan and the arm is withdrawing (R0020–R0022). They appear close together, but these images cannot determine exact three-dimensional overlap or support relationships.

At **step 3**, grading first reports:

- `all_in_pan:true`
- `xy_sep:true`
- `z_sep:false`
- `gripper_far:true`
- overall `success:false`

The accompanying fields are `min_xy_distance:0.06` and `min_z_distance:0.02`; their names alone do not establish whether they are measured distances or criterion parameters (R0123–R0124).

The same individual VLA call also reports **0.906 m base drift**, versus approximately 0.002 m in each preceding call. Its endpoint has no current grasp/contact, although a grasp was detected during the call (R0108, R0115, R0121–R0122). Thus, placement and substantial withdrawal occurred within one full-body skill execution—not through a separate Planner-issued navigation command.

The video independently shows the viewpoint moving away from the pan toward the refrigerator around **40.45–49.0 s** (R0023–R0027). The step-3 images are refrigerator-facing, with the pan outside the principal view (R0125–R0127). This establishes loss of a useful arrangement-working position; it does not establish why the skill withdrew.

### 4. Two further full-body calls fail to re-engage

The Planner recognized that placement was not accepted and requested another full-task call to adjust it. After that call made no contact, it allowed one more continuation (R0296–R0297).

At **steps 4–5**, both calls report no detected grasp, no grasp contact and no held object. The arrangement feedback remains unchanged, and success remains false (R0129–R0138). Meanwhile, the end effector falls from approximately 1.15 m to 0.66 m in height, away from the pan-working region (R0128, R0135).

The corresponding broad visual phase shows prolonged refrigerator-facing behavior and subsequent arm lowering around **49–78.8 s**, without visible vegetable manipulation (R0027–R0041). The Planner then explicitly recognized two unproductive calls and the stove’s disappearance from the main view (R0298).

### 5. Navigation restores visibility but only partly achieves the requested approach

Recovery began with a base turn, fresh surface localization and navigation:

- **Step 6:** the turn completed with `ok:true` (R0143).
- **Step 7:** navigation reached 0.639 m from its target, within the requested 0.65 m tolerance (R0150).
- **Step 8:** a closer approach stopped after 300 steps at 0.680 m, outside its 0.60 m tolerance, returning `ok:false` and `stuck:false` (R0157).

Thus, the second navigation call failed its own distance objective, even though it moved the robot and improved the view. The video shows the stove and loaded pan returning into view around **80.9–87.3 s** (R0042–R0045).

The Planner refreshed vegetable locations and switched to `rldx_arm` to constrain further base movement (R0258–R0260, R0304–R0305). Its assertion that the vegetables were reachable was not a demonstrated successful grasp configuration.

There is also a secondary posture concern: recorded base height increases from roughly 0.70 m before navigation to 0.753 m at step 8, while close views at steps 7–8 are dominated by cabinet geometry (R0142, R0149, R0156, R0154, R0161). This could be consistent with unfavorable proximity or contact, but neither collision nor its role in later failure is established.

### 6. Constrained-arm attempts and direct staging do not change the arrangement checks

At **steps 9–10**, two constrained-arm calls produce arm motion but report no detected grasp or grasp contact. Placement and separation feedback remain unchanged (R0164–R0173). In particular, step 9’s `peak_lift:0.576` is **not evidence that a vegetable was lifted**, given the absent grasp evidence.

The Planner then directly moved the open gripper through two elevated waypoints. Both `move_to` calls reached their requested positions closely—approximately 11 mm and 8 mm final errors (R0178, R0185). This is genuine positioning progress, distinct from task completion.

The **step-12 close-up** clearly shows both vegetables within the pan, with distinguishable potato and broccoli bodies and the broccoli stalk directed toward the potato (R0189). It does not conclusively show stacking, nor prove adequate clearance everywhere. `gripper_far` becomes false during this close approach, while `z_sep` remains false (R0186).

Despite this improved staging, **steps 13–14** again report no detected grasp/contact and no grading improvement (R0192–R0201). The Planner describes the skill as withdrawing without changing the vegetables (R0311–R0312). Video frames similarly show an approach around **134.15 s**, followed by withdrawal and an extended largely stationary phase (R0067–R0082, 134.15–166.1 s).

### 7. Fallback grasp remains unverified; final continuations do not recover

After reading historical manipulation notes, the Planner localized the intended broccoli region and issued a scripted grasp at approximately `[3.859, -1.460, 1.003]`, with a −0.025 m offset (R0274–R0278, R0313). Those notes explain part of its decision context; they are not evidence that the intervention would work.

At **step 15**, the scripted tool returns `ok:true`, a raised end-effector position and partially closed gripper joints—but **no object identity or confirmed grasp result** (R0206). Images do not clearly establish a carried broccoli, and the Planner itself acknowledges that uncertainty (R0209–R0211, R0314). The video shows a renewed close approach and withdrawal around **168.25–174.6 s**, without an unequivocal successful lift-and-reseat sequence (R0083–R0086).

The last two arm calls, **steps 16–17**, again report no detected grasp/contact. Final grading remains `all_in_pan:true`, `xy_sep:true`, `gripper_far:true`, `z_sep:false`, and `success:false` (R0213–R0222). The final images still show both vegetables in the pan (R0223–R0225; R0099, 202.3 s).

The Planner saved an audit and finished with status `stuck` (R0284–R0287). This was a reporting decision, not a later verification stage.

## Explanations, competing evidence and unresolved issues

### What is strongly supported

The failure after transfer is principally **failure to obtain an accepted arrangement, followed by repeated failure to re-engage the objects productively**. The large withdrawal at step 3 worsened the working view and position. Later navigation and direct arm staging recovered visibility and proximity, but not effective rearrangement.

Every recorded VLA invocation ended with `status:"cap"` after 40 chunks/320 applied steps. Their `ok:true` values indicate successful execution of the call, not satisfaction of the task. The scripted grasp similarly completed without establishing object acquisition (e.g., R0122, R0192, R0206, R0220).

### Why `z_sep` remained false is unresolved

A physical arrangement problem—such as orientation, height relationship or local overlap—is possible. However, the step-12 close-up shows distinct bodies rather than obvious one-on-top-of-the-other stacking, and `xy_sep` is already true (R0186, R0189).

Alternatively, the evaluator may impose a geometric condition not reliably inferable from ordinary visual “non-overlap.” Its implementation is absent. Consequently, neither **“the broccoli was definitely stacked on the potato”** nor **“the evaluator was defective”** is supported. `z_sep:false` is the persistent reported unmet arrangement predicate, not a verified physical mechanism.

### Why later skills withdrew or failed to contact

If the learned policy treated “both vegetables in the pan” as effectively complete, repeated full-task prompts could have elicited retreat instead of fine rearrangement. Withdrawal even after close staging is consistent with that hypothesis (R0188–R0195), but does not prove it.

Poor orientation, occlusion, approach geometry or residual reach limitations are competing explanations. The failed closer-navigation target supports concern about setup; successful direct positioning over the pan weakens a simple claim that the area was wholly unreachable.

The raw `vla_desync` flag changes after analytic interventions and returns false after VLA calls. Its semantics are unspecified, and unproductive behavior also occurs with it false. It therefore cannot establish a synchronization fault as the cause (R0245, R0247, R0269, R0271).

## Final synthesis

**The robot transferred both vegetables into the pan, but never achieved the recorded arrangement criterion.** After broccoli placement, substantial full-body withdrawal was followed by repeated nonproductive calls. Navigation, elevated arm staging and an unverified fallback grasp restored access intermittently without resolving `z_sep`.

The narrowly supported avoidance lesson is to distinguish **call completion, object acquisition, placement and arrangement acceptance**, and to avoid treating repeated capped, no-grasp calls as evidence of recovery. Before prescribing a specific reseating motion, the unresolved separation criterion and actual object-support geometry would need clarification; this record does not justify a particular corrective displacement.