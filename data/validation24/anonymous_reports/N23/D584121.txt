# N23 trajectory diagnosis

## Task and evidence limits

The task required moving the **bun onto the dining-table plate**, placing the **condiment bottle beside that plate**, and then retrieving the **sausage from the fridge and placing it on the same plate** (R0001). The initial bun-supporting plate beside the toaster was distinct from the destination plate on the stool-side dining surface (R0104–R0106; R0132–R0134).

Evidence includes sampled video frames, step-indexed camera images, robot states, tool feedback, benchmark predicates, and historical Planner commentary. Video seconds and tool steps have **no established exact correspondence** (R0002–R0003). Below, they identify separate evidence sequences, not synchronized timestamps. Missing contact forces, continuous depth, complete simulator state, and continuous wrist imagery limit conclusions about collisions, grip security, and object loss. Planner explanations and saved summaries are interpretations, not independent verification.

**Outcome:** the bun placement succeeded and remained registered; neither condiment placement nor sausage placement succeeded. The trajectory nevertheless contains meaningful initial progress, a possible brief bottle acquisition, and a distinct, unsuccessful fridge-recovery phase.

## Chronological process and important findings

### 1. Initial localization and successful bun acquisition

The initial images show the bun on a small plate beside the toaster and a tan condiment bottle above it in an open upper-cabinet area. The destination plate and sausage are not visible there (R0104–R0106, step 0). Benchmark feedback initially marks all requested object-placement conditions false, with the destination plate already on the table (R0102).

The Planner sampled image pixels for the visible targets and then dispatched the entire task to `rldx_skill`, rather than issuing a separate bun-only manipulation command (R0207–R0211; R0251–R0252). Back-projection returned valid coordinates, but validity alone does not establish the semantic identity of the sampled surfaces (R0208, R0210).

At approximately **2.3–6.85 s**, the gripper approaches the bun, and the source plate subsequently appears empty as the robot turns away (R0005–R0007). Step 1 independently supports acquisition: the bun fills the close-up image, and feedback identifies `hotdog_bun` with grasp contact and `grasped=true` (R0112, R0108). This is genuine progress, not merely a successful tool return.

### 2. Slow table approach, followed by successful placement

The robot carries the bun toward the destination surface. Video samples show stretches of little visible progress around **18–25 s** and especially **36.65–52.7 s**, with the bun still near the gripper and the destination plate nearby (R0012–R0015; R0020–R0027). These establish prolonged similar poses, not their mechanical cause.

At steps 2–4, images and feedback continue to support bun retention, while `bun_on_plate` remains false (R0119, R0126, R0133; R0115–R0130). The Planner localizes the destination plate after step 2 and repeatedly continues the full-task skill, citing retained contact and approach progress (R0215–R0216; R0255–R0258). The record does not show those plate coordinates being supplied as a separate motion target.

The robot then moves around to the stool side, visible around **55–64 s**, and extends over the destination plate around **66–71 s** (R0028–R0035). At step 5:

- `bun_on_plate` changes to **true**;
- `grasped` and `grasp_contact` are **false**;
- `gripper_far_from_objects` is **true**.

Together these support a completed release onto the plate rather than continued holding above it (R0136–R0137). Later images clearly show the bun resting on the destination plate, both at step 6 and around **93.95–98.55 s** (R0146, R0148; R0045–R0047).

Thus the early slowdown did not become a persistent placement failure.

### 3. Temporary loss of useful forward view after placement

Around **75.6–89.35 s**, the agent camera is dominated by a nearby wall or panel, obscuring the task scene (R0037–R0043). The step-5 agent image similarly shows an obstructed view, while the other images show the arm near a potted plant on the dining surface (R0139–R0141).

This is an observation and positioning anomaly, but it does **not** establish collision, penetration, or intentional plant manipulation. Useful scene visibility returns around **91.65 s**, and the bun remains on its plate (R0044–R0047). The subsequent return to the source area demonstrates recovery from this local visibility/positioning episode.

### 4. Condiment interaction without delivery

The robot returns to the original counter and raises the gripper toward the bottle around **110–114.6 s** (R0052–R0054). Step-7 images likewise show close alignment with the bottle, although the tool reports no detected grasp or grasp contact (R0153–R0155; R0150). The Planner treats this approach as progress and continues the skill (R0261).

A significant detail appears at **116.85 s**: the bottle is below its earlier cabinet position and appears between or immediately adjacent to the fingers (R0055). This supports at least displacement and possibly a brief grasp. At **119.15 s**, the fingers appear empty as the robot turns toward the fridge (R0056).

The supplied views do not resolve whether the bottle slipped, was released, or was never securely captured. Its final resting location is not shown. Consequently:

- “The bottle was never interacted with” would be unsupported.
- “The bottle was successfully transported” would also be unsupported.
- A specific drop location or release mechanism cannot be assigned.

By step 8 the robot is at the fridge with no reported object grasp, and both condiment predicates remain false (R0157–R0158, R0160–R0162). The Planner explicitly recognizes that condiment placement has not registered but chooses to continue the sausage portion (R0262). This leaves an acknowledged unmet subgoal rather than demonstrating completed sequencing.

### 5. Repeated fridge manipulation without opening or sausage acquisition

From approximately **123.75–160.4 s**, the gripper repeatedly changes height and orientation near the fridge handles and door front. No sampled frame shows an open door or exposed contents (R0058–R0074).

The step evidence shows substantial arm movement but almost no base displacement during two further skill executions:

- Step 9 reports base drift of **0.001 m**, no detected grasp, and unchanged task progress (R0163–R0165).
- Step 10 again reports **0.001 m** base drift, with the end effector lower at about **0.708 m** world height (R0170–R0172).

Step 10 contains an important feedback ambiguity: `grasped=true` and `grasp_detected=true`, but `grasp_obj=null` and `grasp_contact=false` (R0171). This is **not evidence of sausage acquisition**. It could reflect an aperture-based grasp indicator or interaction with unlabelled geometry; the detector implementation is unavailable. The images show the hand near the lower handle region, without an identifiable carried object (R0174–R0176).

The Planner describes these calls as producing no object contact or progress and decides to restage (R0263–R0264). That interpretation fits the absence of identified-object contact and task progress, but should not erase the positive generic grasp flags.

### 6. Explicit recovery commands also miss their targets

The Planner samples the presumed handle and receives a median coordinate near **[5.284, −1.519, 1.192]** (R0233–R0234). It then requests an open-gripper arm motion intended to raise and retract the hand (R0265).

The actual `move_to` execution at step 11 fails its positional target:

- Target: **[5.003, −1.567, 0.958]**
- Returned position: **[5.155, −1.664, 0.798]**
- Residual distance: **0.241 m**
- Result: **`ok=false` after 200 steps**

The hand opens and rises somewhat relative to step 10, but does not achieve the requested staging pose (R0170, R0177–R0178). “Restaging was attempted” is therefore more accurate than “the arm was successfully restaged.”

Next, `navigate_to` targets the localized handle’s horizontal coordinates with a **0.7 m** tolerance. It returns **0.834 m** away after 300 steps, with `ok=false` and `stuck=false` (R0185). The latter means that this tool’s stuck detector did not trigger; it does not mean the approach succeeded.

The recorded base height also rises from roughly **0.701 m to 0.753 m**, accompanied by asymmetric finger positions (R0177, R0184). These are unusual state changes, but without contact information they do not identify a collision or its cause.

After another localization, the Planner judges the handle approximately reachable and resumes the full-task skill (R0239–R0241; R0267–R0268). Reachability remains a Planner estimate, not a verified recovery result.

### 7. Final retries preserve the failure

Steps 13 and 14 execute the full-task skill again. Both report no grasp contact, no identified object, and unchanged placement predicates (R0192–R0201). The arm moves upward and away from its previous low pose; the end-effector height reaches approximately **1.61 m**, then **1.82 m**, without acquiring an object (R0191, R0198).

Late video samples show continued repositioning beside the closed fridge through **217.7 s**, not retrieval or return to the dining plate (R0086–R0099). The Planner saves a report and finishes as `stuck` (R0245–R0248). Those administrative calls add no later physical verification.

## Explanations, competing evidence, and unresolved issues

- **Bun approach difficulty was recoverable.** Repeated similar poses and delayed placement could reflect approach geometry, conservative control, or policy hesitation. Retained bun contact and eventual correct placement argue against an early grasp-loss explanation (R0122–R0137).

- **The condiment failure may involve transient acquisition followed by loss or release.** The bottle’s apparent displacement at 116.85 s supports that possibility; endpoint no-grasp feedback cannot rule out an intervening brief grasp. However, sparse imagery cannot distinguish slipping from commanded release or unstable contact (R0055–R0056; R0157).

- **Fridge access/manipulation is the clearest persistent bottleneck.** Repeated handle-area motions, a closed door, and unsuccessful explicit staging support this diagnosis. Poor approach geometry, orientation error, controller limitations, obstruction, or incorrect handle targeting remain competing explanations. Valid back-projections establish sampled surface coordinates, not a usable grasp or opening trajectory (R0234, R0240).

- **The Planner continued despite incomplete recovery and an unmet condiment subgoal.** Its decisions are documented, but the record cannot prove that a different prompt or subgoal decomposition would have succeeded. Historical claims that continuation was “required” do not establish any actual requirement (R0257, R0269).

- **Tool completion and task success diverged throughout.** There were twelve separate `rldx_skill` calls using the same full-task prompt. Each returned `ok=true` but `status="cap"` after 40 chunks/320 actions—not a task-success declaration. Explicit arm and navigation calls returned `ok=false`; benchmark success remained false (R0108–R0199). Offline `vla_desync` flags change around the explicit interventions, but their meaning and causal relevance are unverified; they do not establish a desynchronization fault (R0232, R0236, R0238, R0242).

## Final synthesis

This was **successful bun transport and placement, followed by unsuccessful condiment delivery and persistent fridge-access failure**. Temporary table-side hesitation and camera occlusion recovered; the later fridge difficulty did not. The attempted arm and base recovery changed the robot’s pose but failed their commanded targets, and subsequent skill executions added no required object relation.

Narrowly supported avoidance lessons are to distinguish **approach from secure acquisition**, **generic grasp flags from identified-object possession**, and **attempted recovery from achieved recovery**. Here, checking those distinctions—and retaining the condiment as explicitly unfinished—would improve progress assessment. The evidence does not support prescribing a particular grasp pose, door-opening motion, or mechanical repair.