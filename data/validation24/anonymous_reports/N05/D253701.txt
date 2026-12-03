# N05 trajectory diagnosis

## Task and evidence limits

The task was to remove the potatoes from the saucepan and place them on the counter plate (R0001). Initially, two differently shaped food objects are visible inside the saucepan: a pale oval object and a curved purple-brown object. The empty tan plate is to the saucepan’s left (R0104–R0106, step 0).

The evidence includes sampled video frames, tool-step images, robot states, tool feedback, benchmark predicates, and historical Planner commentary. Video seconds and tool steps **cannot be aligned exactly** (R0002–R0003). The recording’s first frame is not guaranteed to be the reset state. Missing continuous wrist views, contact forces, and object trajectories limit conclusions about grasp mechanics and the missing object’s final location. Planner explanations are treated as interpretations, not ground truth.

**Overall finding:** one potato reached and remained on the plate. During that transfer, the saucepan also moved substantially and subsequently passed below the visible work surface. The second potato was not recovered. Repeated skill calls and a small base repositioning produced no further task progress.

## Chronological process and important findings

### 1. Localization and repeated unsuccessful approaches

The Planner inspected the scene and sampled depth at locations interpreted as the two potatoes, saucepan, and plate (R0177–R0186; R0219–R0220). The returned samples were valid, but valid back-projections alone do not establish object identity, collision-free reachability, or a feasible grasp.

The first two `rldx_arm` calls used the complete task instruction. Both exhausted their 40-chunk, 320-action-step limits, reporting `ok: true` but `status: "cap"`, with no detected grasp and neither potato on the plate (R0108–R0117, steps 1–2). At step 2 the gripper was nearly closed, yet the images still showed both potatoes in the pan (R0114–R0119). Thus gripper closure did not establish successful acquisition.

The video likewise shows repeated lowering, slight reorientation, and withdrawal around the pan rather than a completed transfer during approximately 0–31.4 seconds (R0004–R0027). These observations support an early approach/grasp stall, without identifying its exact mechanical cause.

### 2. A successful positioning correction, but no immediate grasp

After acknowledging two unsuccessful attempts, the Planner re-localized what it called the “left potato” and commanded an open-gripper pose above it (R0191–R0193; R0223–R0225). The sampled surface location was approximately `(3.439, −0.396, 1.010)`; the commanded end-effector height was `1.15`.

The `move_to` call reached within approximately 5.8 mm of its commanded position and opened the gripper (R0122, step 3). Images confirm that the hand was repositioned above the pan, with both food objects still inside (R0125–R0127). This was **positioning success**, not potato-transfer success.

The next arm-skill invocation again reached its action cap without a detected grasp or plate progress (R0129–R0134, step 4). The Planner then authorized another continuation (R0226). In the video, a changed approach is visible around 32.8 seconds, followed by further movements over and into the pan through approximately 53.25 seconds (R0028–R0043). Exact correspondence to the individual calls is unknown.

### 3. One-potato transfer accompanied by saucepan displacement

The central physical event occurs around **54.65–60.1 seconds**:

- At 54.65 seconds, the saucepan’s orientation has changed markedly from its earlier open-top resting pose (R0044).
- At 56.0 seconds, it is displaced toward the plate and front of the counter, tilted beneath the moving gripper (R0045).
- At 57.35–58.75 seconds, the gripper is over the plate while the pan remains displaced underneath/beside it. A pale oval object is still visible inside the pan at 58.75 seconds (R0046–R0047).
- By 60.1 seconds, the curved food object rests on the plate. A portion of the saucepan is visible at the bottom of the image, below the countertop edge; subsequent frames show the exposed cooktop rather than the pan in its original location (R0048–R0050, 60.1–62.85 seconds).

This is stronger evidence than simply saying that the saucepan “disappeared”: it visibly moved with the manipulation and then descended out of the main work-area view. However, the frames do not establish its eventual landing position or whether the remaining potato stayed inside.

Separately, **tool step 5** records the only positive grasp detection: `grasp_obj: "vegetable1"`, followed by an open gripper and `grasped: false` at return (R0136). Benchmark progress changed to `veggie1_in_plate: true`, while `veggie2_in_plate` remained false (R0137). Returned images also show one food object on the plate and the saucepan absent from its previous cooktop position (R0139–R0141).

Together, these observations support a completed release onto the plate, not a failed transfer merely because the gripper was empty afterward. They also associate the plated object with benchmark identity `vegetable1`; the tool’s identity label should not be used to infer every earlier visual identity.

The saucepan displacement occurred within the skill’s execution. There is no separate Planner command to lift, carry, or discard the pan. The Planner had requested the full potato-transfer task, not an explicit pan-moving subgoal.

### 4. Continued arm calls did not recover the remaining potato

After step 5, the Planner recognized the first placement and continued the same arm skill for the second potato (R0227). Following step 6, it explicitly reported that the second potato was not visible, but chose one more continuation (R0228).

Both calls ended at their caps without a detected grasp; the task predicates remained one potato plated and one unplated (R0143–R0152, steps 6–7). The reported `peak_lift` declined from `0.115` to `0.02`, and the returned gripper remained open. These diagnostics indicate little productive acquisition activity, not verified lifting of the missing object.

The video shows the hand largely hovering near the exposed cooktop, with only small changes in pose and no second transfer, from roughly 62.85 seconds onward (R0050–R0074). The first potato remains on the plate.

### 5. Limited search and full-body recovery also failed

The Planner then proposed inspecting floor geometry and backing away to search for the displaced pan and potato (R0229–R0230). The navigation-view query for heights `0–0.12` returned zero clusters and zero matching pixels (R0203–R0204). That result does **not** prove that the objects were absent from the floor: it only establishes that the query found nothing in its available view and height range.

At step 8, `move_base` completed, moving the base approximately **4.7 cm backward** (R0157). The command’s `forward: -0.3` is therefore not evidence of a 30 cm displacement. Returned views still did not reveal the saucepan or remaining potato (R0160–R0162).

After refreshing samples interpreted as the plate location, the Planner switched to `rldx_skill`, described in its commentary as enabling base motion (R0207–R0209; R0231–R0232). The tool feedback distinguishes these calls from the earlier arm calls by reporting `base_clip: null`.

The two full-body calls:

- each applied 320 action steps and ended at `status: "cap"`;
- reported no detected grasp;
- produced no additional plate progress;
- showed approximately 4 cm and 1 mm of base drift, respectively (R0164–R0173, steps 9–10).

Late video frames show only small scene/robot shifts, with one potato still on the plate through 129.75 seconds (R0075–R0099). No successful reacquisition is visible.

The Planner saved a report and ended with `status: "stuck"` (R0213–R0216). This finish acknowledgement is an administrative endpoint, not an independent physical verification.

## Explanations, competing evidence, and unresolved issues

### Early grasp difficulty

**Conditional explanation:** the repeated approaches and empty near-closure could reflect unsuitable finger alignment, approach orientation, or interference from the pan rim or neighboring potato. The repeated in-pan approaches and step-2 empty closure support that possibility (R0011–R0027; R0114–R0119).

However, no contact-force evidence distinguishes these mechanisms. The eventual transfer also argues against an absolute inability to reach or grasp any potato. Although progress followed re-staging, the first post-re-stage call still failed, so the positioning correction cannot be credited as a proven cause of success (R0129, R0136).

### Pan movement during the successful transfer

**Conditional explanation:** unintended contact or mechanical entanglement between the hand, food, and pan could have carried the saucepan along during potato extraction. Its movement close beneath the hand supports this interpretation (R0044–R0047).

Alternatives include pushing or tipping rather than a sustained pan grasp, or a contact interaction not resolvable at this image resolution. The only detected grasp identity is `vegetable1`, not the saucepan (R0136). That does not rule out pan contact, but it prevents asserting a confirmed deliberate or detected pan grasp.

The downward pan trajectory makes departure from countertop support plausible. A floor landing, the second potato’s release, and the precise responsible contact are **not observed**.

### Persistent recovery failure

**Conditional explanation:** loss of a visible, localized remaining target may have left the skill unable to initiate another useful acquisition. The hover-like motion, missing object in returned views, and repeated negative grasp feedback support this (R0143–R0176).

A policy stall, unsuitable recovery pose, or poor search coverage could also explain the outcome. The small base retreat did not demonstrate a meaningful inspection of the area below the counter. The blue circular feature on the exposed cooktop is not established as the missing potato and should not be assigned that identity.

Offline `vla_desync` flags occur at initialization and after direct movement interventions, whereas subsequent skill-return records show false (R0178, R0194–R0196, R0206, R0210–R0212). Without defined semantics or action-level synchronization evidence, these flags do not establish a causal synchronization fault or what the Planner knew.

## Final synthesis

This run achieved **partial task success with a consequential scene disturbance**: after repeated unsuccessful approaches, one skill invocation placed a potato on the plate while the saucepan also moved and descended out of the work-area view. The second potato’s final location remained unresolved. Subsequent arm continuations, a narrow geometry query, a small retreat, and two full-body calls did not recover it.

The final benchmark result is consistent with the visible outcome: `veggie1_in_plate: true`, `veggie2_in_plate: false`, `gripper_far_plate: true`, and overall success false (R0172–R0173). Tool `ok: true` and completed calls never implied full task success.

The narrowly supported avoidance lesson is to distinguish **successful food placement from preservation of the surrounding scene**. Following visible pan displacement and loss of the remaining target, renewed localization with actual coverage of the missing area would be better justified than treating repeated full-task calls as evidence of recovery. The supplied record does not establish a safe retrieval route or a specific grasp correction.