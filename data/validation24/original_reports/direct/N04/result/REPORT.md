# N04 trajectory diagnosis

## Task and evidence limits

The task was to open the toaster oven and place **bread and sausage on its rack**, while leaving **tomato and onion on the plate**. This interpretation is consistent with the task-progress fields and the visible four ingredients, not merely the Planner’s description (R0001, R0102, R0105, R0181).

The evidence comprises supplied video frames spanning 0–81.35 seconds, tool-step images and feedback for steps 0–6, and historical Planner messages. **Video time, tool steps, and wall-clock time have no established exact correspondence**; the sequences below are compared without assigning precise call boundaries to video frames (R0002–R0003). The first video frame is not guaranteed to be the reset state. Low resolution, occlusion, and missing continuous wrist/depth/contact evidence limit conclusions about transient contact and grasp mechanics.

## Chronological process and important findings

### 1. Inspection and localization: correct object selection, uncertain toaster targeting

Initially, the toaster is left of the plate, with its front door visibly closed. The plate contains yellow-brown bread, an elongated sausage, a red tomato, and a purple onion. The robot is positioned to the right (R0004, video 0 s; R0104–R0106, step 0). Initial grading reports neither heatable ingredient in the toaster and both cold ingredients still on the plate (R0102–R0103).

The Planner inspected the scene, requested five batches of pixel-to-world projections, and declared the ingredients and toaster within arm reach (R0149, R0151–R0160, R0181–R0182). The projection results contain valid numerical coordinates, but that establishes neither correct semantic targeting nor a feasible door-opening pose.

There is a specific localization concern: the pixel group later reused for “re-localizing the toaster”—`(110,45), (110,65), (110,85)`—lies above most of the visible appliance, around the backsplash/hood region in the agent view, rather than on its door handle. Those points all return height `1.2399` (R0104, R0151–R0152, R0167–R0168). This weakens the Planner’s claim of having localized the toaster’s actionable geometry. It does **not** establish that these coordinates caused the later skill failure: the VLA calls received the task text, not these coordinates.

### 2. First arm-skill execution: approach near the plate, no completed manipulation

The Planner invoked `rldx_arm` with the entire task instruction (R0161). In the early video, the arm lowers and rotates toward the plate and the toaster’s right-front vicinity, partially obscuring the ingredients. It remains near that area around 6–11.15 s, then withdraws upward/right by approximately 12–15.4 s. No door opening or ingredient transfer is visible (R0005–R0022).

The first call’s feedback is important but ambiguous:

- `grasp_detected: true`, with `grasp_obj: "bread"`;
- `grasp_contact: false` and `grasped: false` at return;
- reported `peak_lift: 0.407`;
- `ok: true`, but `status: "cap"` after 40 chunks / 320 applied action steps (R0108, step 1).

This supports a **bread-associated detector event**, not a verified successful pickup or sustained grasp. The `peak_lift` field is not sufficient evidence that bread itself rose by that amount. Returned images show all four ingredients still on the plate; neither heatable ingredient satisfies the toaster predicate (R0109–R0113).

The Planner described the event as “bread contact” and chose continuation to preserve motion history (R0184). That wording is stronger than the supplied contact evidence. A transient contact or failed grasp remains possible, but so does a detector event without effective object capture.

### 3. Two arm continuations: persistent nonprogress

The Planner repeated the same full-task arm call twice, acknowledging after the first continuation that there was no visible progress and that the toaster remained closed (R0163, R0165, R0185).

Both calls again reached the 320-step cap. Neither reported a grasp detection or current grasp/contact; reported peak lifts were `0.001` and `0.0` (R0115, R0122, steps 2–3). Returned images and progress fields remained unchanged in task-relevant terms: closed door, ingredients on the plate, neither bread nor sausage in the toaster (R0116–R0127).

The video independently shows a prolonged interval of very little visible movement, approximately **15.4–47.95 s**, with the arm held to the right and the plate and closed toaster unchanged (R0022–R0060). This is consistent with the recorded nonprogress, but it cannot be partitioned precisely between calls.

The supported finding is a prolonged ineffective execution period, not a proven software freeze: small endpoint changes are recorded, and substantial movement resumes later.

### 4. Recovery intervention: repositioning succeeded, task recovery did not

After two no-contact continuations, the Planner reprojected the same toaster-designated pixels and commanded a free-space restage. Its stated intention was to move the empty gripper roughly 0.25 m toward the toaster while remaining above the counter (R0186–R0187).

The `move_to` command targeted `[0.749, -1.306, 1.3]` and returned an end-effector position approximately **4.5 mm from that target**, after 19 steps (R0128–R0129, step 4). The images confirm a changed arm pose (R0132–R0134). In video, a clear repositioning occurs around 48.8–49.65 s (R0061–R0062), without a demonstrated exact step alignment.

This was genuine **positioning success**, but not door manipulation or ingredient-placement success. All task predicates remained unchanged (R0130–R0131). Neither “free space” nor improved handle accessibility is independently established by the successful coordinate arrival.

### 5. Two full-body skill calls: more motion, still no door opening or transfer

The Planner switched to `rldx_skill` so that base adjustment could be used, then continued it once after another unchanged result (R0171, R0173, R0188–R0189).

Each call again applied 320 action steps and returned `status: "cap"`, with no detected or retained grasp. Reported base drift increased to `0.013` and `0.052`, compared with `0.001–0.003` in the arm calls (R0136, R0143). Thus, changing the execution mode did produce different robot motion; it did not produce the required object-state changes.

Visually:

- Approximately **49.65–65.1 s:** the arm largely holds its new pose with minor adjustments (R0062–R0080).
- Approximately **65.95–71.95 s:** scene framing changes consistently with robot/base movement (R0081–R0088).
- Approximately **72.8–81.35 s:** the arm returns toward the plate, rotates and lowers near the ingredients, then changes pose again at the end. No ingredient is visibly carried to the toaster, and its door remains closed (R0089–R0099).

The final step images still show bread and sausage on the plate, with tomato and onion also visible in the broader view (R0146–R0148). Final grading reports both toaster-placement predicates false, both cold-item retention predicates true, and overall success false (R0144–R0145).

### 6. Termination and reporting

The Planner recorded the outcome as unsuccessful and finished with status `stuck` (R0175–R0178, R0191). That conclusion agrees with the visible final state and grading. The saved summary’s “bread contact” wording retains the earlier evidential overstatement.

File-write completion and the `finish` acknowledgement are administrative outcomes, not additional physical verification (R0176, R0178).

## Explanations, competing evidence, and unresolved issues

### Execution stalled, but the underlying mechanism is unproven

The strongest process-level diagnosis is **initial approach without effective manipulation, followed by prolonged low-progress behavior and unsuccessful restaging**. Four skill calls after the first produced no grasp detection, and every skill call exhausted its configured action budget (R0108, R0115, R0122, R0136, R0143).

If the policy entered a persistent unproductive behavior pattern, repeating the same prompt and execution context could have prolonged it. However, neither internal policy state nor the claimed preservation/reset of motion history is available. “Continuation” and “fresh attempt” are Planner descriptions, not independently verified execution semantics.

### Door access was never achieved

Across supplied video samples and returned images, no handle acquisition, door rotation, or rack exposure is established. Consequently, there is no evidence of a successful placement phase that later failed. The failure remained earlier in the manipulation sequence (R0004–R0099; R0111, R0125, R0146).

A poor approach pose, orientation, or target localization could explain this. Conversely, the initial plate-directed motion and bread-associated detection could reflect an ingredient-first behavior rather than an attempted door-opening sequence. The evidence does not establish the VLA’s intended subgoal, a collision, a jammed door, or an unreachable handle.

### Tool operation, individual skill execution, and grading must remain separate

All five VLA calls returned `ok: true`, but each ended at `status: "cap"`—not demonstrated task completion. The explicit `move_to` reached its target, while task grading stayed false. Cold-item preservation succeeded throughout the recorded checkpoints, but that alone did not satisfy the task (R0102–R0145).

Offline `vla_desync` flags are true at initial inspection and after the manual move, then false after skill calls. Their operational meaning is unspecified, and they do not establish a synchronization fault or Planner knowledge of one (R0150, R0162–R0166, R0170–R0174).

## Final synthesis

**The robot never established access to the rack or transferred either heatable ingredient.** It approached the plate, produced one uncertain bread-associated grasp signal, withdrew into a long low-progress interval, successfully changed its starting pose, and made two further ineffective full-body attempts. Tomato and onion remained on the plate, and termination as `stuck` was supported.

Narrowly supported avoidance measures are to distinguish detector events from verified grasps, verify that toaster-designated pixels actually identify the handle/access geometry, and treat repeated capped calls with unchanged object state as nonprogress rather than successful execution. The evidence does not justify a specific corrective grasp, door trajectory, or controller change.