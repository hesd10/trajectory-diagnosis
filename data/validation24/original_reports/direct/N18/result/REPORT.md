# N18 trajectory diagnosis

## Task and evidence limits

The task was to move the two fruits from the refrigerator onto the cutting board by the sink, while leaving the non-fruit items inside. “Make a fruit bowl” did not explicitly require cutting fruit or obtaining a separate bowl (R0001).

The evidence contains tool-step states, returned camera images, Planner commentary, and sampled frames from a 160-second agent-view recording. **Video seconds and tool steps have no established exact correspondence**; they are cited separately below. The video does not necessarily begin at reset, and continuous wrist views, contact forces, and precise scene geometry are unavailable (R0002–R0003). Historical Planner statements and its saved summary are interpretations, not independent verification.

**Overall finding:** The robot acquired the first fruit, spent an extended period maneuvering around the fridge opening, lost or released its hold onto a lower shelf, then successfully regrasped it. It nevertheless never progressed to board placement. Recovery restored possession, not task completion.

## Chronological process and important findings

### 1. Inspection and delegation to the full-task skill

At tool step 0, the refrigerator was already open. The images show a yellow-green, pear-shaped fruit and an orange-colored round fruit on the upper shelf, alongside a pink bottle; a dark brown handled container sits below (R0104–R0106). Later grasp images and feedback associate the yellow fruit with `fruit1`. The remaining round fruit is consistent with `fruit2`, although its exact species is not established. The mapping of the bottle and container to the individual non-fruit indices is unspecified.

Initial grading reported neither fruit on the board, both non-fruit objects in the fridge, and `gripper_far: true` (R0102). This is a task-state assessment, not evidence of earlier actions.

The Planner inspected the state, requested six nav-view back-projections, and read a historical memory document before starting manipulation (R0177–R0182). All six projected pixels returned valid coordinates, but that establishes neither correct semantic identification nor destination localization. The Planner explicitly stated that the board was outside the current view and delegated repositioning and transfer to the full-body skill (R0209–R0210).

Thereafter, the recorded physical execution consisted of **ten calls to the same `rldx_skill`, each carrying the unchanged full-task instruction**. No separate analytic motion or destination-localization call appears between them (R0183, R0185, R0187, R0189, R0191, R0193, R0195, R0197, R0199, R0201).

### 2. Initial acquisition worked, but did not become transport

In the video samples, the arm reaches toward the upper shelf during approximately **0–6.75 seconds**, then lowers and withdraws toward the opening during **8.4–18.5 seconds**. The fruit is frequently obscured by the arm, so these frames alone do not establish an uninterrupted grasp (R0004–R0015).

The returned step-1 evidence is clearer: the yellow fruit appears directly in front of the wrist, and the tool reports `grasp_obj: fruit1`, positive grasp contact, `grasped: true`, and `peak_lift: 0.21` (R0108, R0112). Step 2 again reports a grasp, with the fruit visible near the fridge’s opening/door-side geometry (R0115, R0119–R0120).

This was real intermediate progress: the robot had selected and acquired a fruit without recorded removal of a non-fruit object. It was not placement success—both board predicates remained false (R0109, R0116).

The Planner continued because it believed the grasp and motion were productive (R0212–R0213). Its statement that the robot was “turning away” is supported by a changed base orientation, but not by subsequent travel to the sink (R0107, R0114).

### 3. Extended local maneuvering became a transfer stall

Across approximately **20–79 seconds**, the sampled video shows repeated small changes around the opening: the fridge frame increasingly occludes the interior, the view returns toward the shelves, and the arm repeatedly approaches and withdraws. There is no visible transition to the sink or cutting board (R0016–R0051). This is not simply immobility; it is motion without demonstrated destination progress.

At tool steps 3–5:

- Grasp contact and `grasped` remained true for `fruit1`.
- `held_apart` became false.
- Neither fruit-on-board predicate changed.
- Returned images continued to show the yellow fruit near the wrist and the arm working around the lower shelf/opening (R0122–R0123, R0126–R0127, R0129–R0130, R0133–R0134, R0136–R0141).

The meaning of `held_apart` is not defined in the supplied evidence. Its change should not independently be treated as proof of slipping or collision.

The Planner initially justified continuation by positive contact and a maintained grasp. By the commentary following step 5, it explicitly recognized a stall near the shelf but chose another unchanged skill call (R0214–R0216). Thus, the absence of placement progress was known to the Planner; it was not merely discovered retrospectively.

### 4. The fruit reached a lower shelf, followed by successful regrasp

A distinct physical state change appears around **84.2–87.55 seconds**: the yellow fruit becomes visible beside the gripper and then rests separately on the shelf below its original location, near the brown container. It remains visibly there through roughly **94.3 seconds** (R0054–R0060).

At tool step 6, the wrist image independently shows the fruit separated from the open fingers on that shelf (R0147–R0148). Tool feedback reports:

- `grasp_contact: false`
- `grasped: false`
- `grasp_detected: true`
- `grasp_obj: fruit1`

(R0143).

The mixed fields do not prove an active grasp. `grasp_detected` may represent an earlier event within the call or another detection criterion; its precise semantics are unavailable. The image and endpoint contact fields support **no current hold**.

The Planner described this as release onto a lower shelf and elected to continue for regrasp (R0217). The evidence establishes shelf deposition, but does not distinguish deliberate placement from slipping or incidental release.

Around **95.95–104.4 seconds**, the arm reaches back toward the shelf and withdraws; the fruit disappears from its resting location (R0061–R0066). At step 7, wrist imagery again shows the yellow fruit at the gripper, and contact/grasp feedback is positive (R0150, R0154). The base also changes position more than in the immediately preceding call, with reported drift of 0.227 (R0149–R0150).

This is a supported recovery of possession. It does not establish that the robot had cleared every surrounding obstacle or begun destination-directed transport.

### 5. Recovery was followed by a persistent holding stall

From approximately **106–159.95 seconds**, the robot remains at the fridge opening. The yellow fruit becomes partly visible beneath the fingers, while the orange-colored fruit, pink bottle, and brown container remain on their shelves. Later samples show very little change beyond small positional adjustments (R0067–R0099).

Tool steps 8–10 agree with this pattern:

- `fruit1` remains reported grasped, with positive contact.
- The end-effector height rises slightly, but the base endpoints stay in the same local area.
- Reported peak lifts decrease from 0.059 to 0.025 to 0.01.
- Neither fruit reaches the board according to grading (R0156–R0158, R0163–R0165, R0170–R0172).

The final wrist image still shows the yellow fruit at the gripper (R0175). This supports a holding stall rather than another unrecovered drop.

The Planner recognized that transport had not begun, made further identical calls, then recorded the run as `stuck` (R0219–R0221). The audit write and `finish` call successfully recorded that decision; they performed no recovery or independent physical verification (R0203–R0206).

## Explanations, competing evidence, and unresolved issues

### Local extraction difficulty is plausible, but collision is unproven

The early repeated maneuvers, close shelf/door geometry, and eventual lower-shelf deposition are consistent with difficulty extracting and stabilizing the fruit. However, there are no contact-force records or precise obstacle clearances. A collision, snag, joint limit, or unstable grasp cannot be identified as the mechanism.

Moreover, the stall persisted after regrasp and outward withdrawal. That weakens an explanation based solely on the fruit being trapped at its original shelf location.

### Failure to transition from grasping to transport is the strongest process-level explanation

The skill repeatedly acquired or retained the correct fruit but did not advance toward the destination. This pattern is supported by the local images, robot endpoints, and unchanged board predicates—not just by the Planner’s final summary.

A destination-grounding or navigation difficulty is possible: the board was not visible during initial inspection, and no explicit later board localization is recorded (R0210; R0179–R0201). Nevertheless, this does **not** establish that the skill lacked destination knowledge or internally failed to search. Internal perception, navigation state, and policy decisions are unavailable.

### Planner continuation prolonged the stall, although early continuation had a reasonable basis

The historical memory document advocated preserving contact-positive VLA continuity (R0182), and the Planner repeatedly invoked that rationale. Initial continuations preserved a real grasp; continuation after step 6 also produced a genuine regrasp. Repetition was therefore not uniformly ineffective.

Later, however, the Planner continued despite explicitly recognizing maintained contact without transport or placement improvement (R0216, R0219–R0220). The supported supervisory issue is **using possession as a reason to continue after it had ceased to demonstrate task progress**. The evidence does not show that any particular alternative motion would have succeeded.

### Tool completion and task grading remained distinct

Every skill call returned `ok: true`, but also `status: cap`, 40 chunks, and 320 applied action steps. These indicate completed bounded execution, not successful transfer (R0108 through R0171, corresponding skill-feedback records).

No tool execution error is recorded. An initial offline raw record contains `vla_desync: true`, but subsequent skill results report false; there is no supported link from that initial flag to the stall (R0178, R0184–R0202).

Task grading consistently reported both board predicates false. Both non-fruit-in-fridge predicates remained true at every recorded endpoint; that supports preservation, not a stronger claim that neither object experienced any contact or small movement between samples. Final success was false (R0102–R0173).

## Final synthesis

The run achieved **fruit selection, initial grasp, and regrasp recovery**, while preserving the non-fruit containment requirements at recorded checkpoints. It failed at the transition from local fridge manipulation to transport and placement. The lower-shelf deposition was an intermediate setback, not the complete explanation: failure persisted after possession was restored.

A narrowly supported avoidance lesson is to distinguish **maintained grasp** from **continued transfer progress** when deciding whether to repeat a capped skill call. Fresh confirmation of destination and extraction clearance would be relevant before a different recovery attempt, but the supplied evidence cannot justify a specific motion, identify a proven mechanical cause, or establish that another attempt would succeed.