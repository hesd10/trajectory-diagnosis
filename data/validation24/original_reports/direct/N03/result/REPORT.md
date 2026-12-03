# N03 trajectory diagnosis

## Task and evidence limits

The task was to open the toaster oven and place **bread and sausage on its rack**, while leaving **tomato and onion on the plate**. That object assignment is supported by the task-progress fields and initial images, not just the Planner’s interpretation (R0001, R0102, R0105, R0210).

The supplied evidence includes sampled video frames spanning 0–111.45 seconds, tool-step images, robot states, tool results, benchmark feedback, and historical Planner statements. **Video seconds and tool steps have no established exact correspondence** (R0002–R0003). The chronology below therefore uses them separately. Frame zero is not guaranteed to be the reset state. Limited resolution, occlusion, and missing contact-force/depth history prevent a definitive diagnosis of physical obstruction or transient grasping.

**Main finding:** The door was opened, but ingredient transfer never became established. Successful waypoint repositioning did not resolve the repeated oven-directed behavior, and the final scripted fallback failed before reaching its grasp target.

## Chronological process and important findings

### 1. Initial localization: correct ingredient roles, mistaken appliance location

At tool step 0, the plate contains four distinguishable objects: elongated bread, sausage, red tomato, and a small round onion. The scene also contains a **slot toaster on the left** and a **door-equipped toaster oven on the right**, initially partly obscured by the robot (R0104–R0106; video R0004, 0.0 s).

The Planner correctly assigned bread and sausage to heating and tomato and onion to preservation. It then localized several image regions through back-projection, but described the relevant toaster as “farther left” (R0172–R0181, R0210–R0211). The returned points were geometrically valid; that does **not** validate the appliance identity assigned to them.

This was a Planner-level localization/identity error. Its operational impact is limited by counterevidence: the subsequent skill received the full task wording, without those appliance coordinates, and approached the actual right-hand oven (R0182, R0111–R0113). The Planner recognized the right-hand oven afterward (R0213).

### 2. First VLA execution: plate interaction, then approach to the oven

In the early video, the gripper lowers over the plate around **2.35–5.85 s**, then withdraws and moves toward the right-hand appliance around **7.05–17.6 s**. No clearly sustained ingredient transport is visible in those samples (R0006–R0019).

The first `rldx_skill` call, ending at **step 1**, reported:

- `ok: true`, but `status: cap`;
- 40 chunks and 320 applied action steps;
- `grasp_detected: true`, `grasp_obj: "tomato"`;
- nevertheless, `grasped: false` and `grasp_contact: false` at return (R0108).

The tomato signal is an important anomaly because tomato was supposed to remain on the plate. It does **not**, by itself, establish that the robot lifted or transported it: detection may describe a transient event or an imperfect classifier response. The returned images still show all four ingredients on the plate, and benchmark feedback preserves `tomato_still_on_plate: true` (R0109, R0113). The reported `peak_lift` likewise cannot independently establish a tomato lift.

At this endpoint the oven door is still closed, with the gripper near its handle (R0111–R0112). Thus, the call completed its allotted execution, not the task.

### 3. Second VLA execution: successful door opening

The next full-task invocation produced the clearest task advance. At **step 2**, the door is lowered outward, exposing the rack; the plate still contains all four ingredients (R0118–R0120). The Planner then described the door as open and continued toward ingredient transfer (R0214).

Independently, the video shows handle-area manipulation around **18.75–22.3 s**, rack exposure by approximately **23.45 s**, and a clearly lowered door by **28.15 s** (R0020–R0028). These observations establish door-opening progress without requiring an exact step-to-video alignment.

However, the second invocation also ended at its cap, with no detected grasp and neither heatable ingredient registered inside the toaster (R0115–R0117). Door opening succeeded; acquisition and placement had not.

### 4. Continued VLA calls: motion near the open oven without transfer

At **steps 3 and 4**, the Planner issued the same full-task prompt again, initially preserving continuity and then allowing “one more uninterrupted attempt” (R0186, R0188, R0215). Both calls returned `ok: true`, `status: cap`, 320 applied steps, and no detected or retained grasp (R0122, R0129).

The images show the open oven and unchanged plate contents. At step 4, a close view is dominated by the rack, placing the end-effector camera near the oven interior rather than an ingredient-acquisition location (R0125–R0127, R0132–R0134).

The video gives this failure a temporal shape:

- Around **30.5–53.95 s**, the arm remains in broadly similar extended poses, with limited visible change.
- Around **55.15–66.85 s**, it changes posture near the oven, still without visible ingredient carriage (R0030–R0061).

This is persistent lack of transfer progress, not proof that the entire robot or simulator froze. The later posture changes and subsequent successful waypoint motions are counterevidence to a general inability to move.

### 5. Planner recovery: successful repositioning above the bread

After recognizing repeated non-progress, the Planner re-localized the bread and chose two free-space waypoints intended to bring the empty gripper above it (R0216–R0219).

The **step 4** back-projection returned a median near **(1.674, −0.450, 0.990)** (R0190–R0191). The two subsequent `move_to` calls reached:

- **Step 5:** within approximately **8.6 mm** of the first waypoint.
- **Step 6:** within approximately **4.5 mm** of the second waypoint, at a height about **0.20 m above** the localized bread surface (R0136, R0143).

The returned images support repositioning toward and above the plate, with the oven still open (R0139–R0148). In the video, a comparable visible departure from the oven toward the plate occurs around **68.05–70.4 s** (R0062–R0064), without asserting an exact correspondence.

This was a genuine **positioning recovery**, but not a grasp recovery: no pickup was commanded by these moves, and task-progress fields remained unchanged (R0137, R0144).

### 6. Restarted skill: return to the oven without an ingredient

The Planner then restarted the full-task skill from the closer approach and allowed one additional continuation (R0219–R0220).

At **steps 7 and 8**, both invocations again exhausted 40 chunks/320 actions with no detected grasp (R0150, R0157). Step images show the robot back at the open oven, while bread and sausage remain on the plate and the visible rack remains unoccupied (R0153–R0155, R0160–R0162).

The video similarly shows withdrawal from the plate region around **71.55–73.9 s**, followed by prolonged oven-area motion through approximately **102.05 s**, with no visible ingredient transport (R0065–R0091).

The repositioning therefore did not resolve the failure to transition from opening the appliance to acquiring ingredients. Across all six VLA invocations, the effective prompt remained the full task and `prompt_overridden` remained false (R0108, R0115, R0122, R0129, R0150, R0157). Their internal subgoal choices are not recorded.

### 7. Scripted fallback: failure during approach, not failed grasp retention

The Planner next re-localized the bread and requested a scripted grasp near **(1.685, −0.437, 0.987)**, with a −0.015 m grasp-height offset (R0200–R0202, R0221–R0222).

At **step 9**, the tool returned:

- `ok: false`;
- `stage: "approach"`;
- 200 executed steps;
- final distance approximately **0.502 m**;
- an open gripper remaining near the oven rack (R0164, R0167–R0169).

This is specifically an **approach failure**. The record does not support saying the bread slipped, the fingers failed to close around it, or the grasp-height offset caused the failure: the tool never reported reaching the grasp stage.

The final video samples likewise keep the robot at the oven while the plate retains its contents through **111.45 s** (R0092–R0099). The Planner then recorded the attempt and finished as `stuck`; those reporting calls did not perform another physical recovery or independent verification (R0204–R0207, R0223).

## Explanations, competing evidence, and unresolved issues

- **Failure to transition between task phases is plausible.** Repeated oven-directed behavior after opening, including after successful repositioning over the plate, is consistent with a VLA policy persisting in an appliance-interaction phase. However, no internal policy state or fixed subgoal plan is available, so a particular reasoning or memory defect cannot be established.

- **A local motion constraint near the oven is also plausible.** Close rack views and the large residual error during the scripted approach are compatible with obstruction, unfavorable arm configuration, or controller limitations. They do not distinguish among those mechanisms. Successful earlier withdrawal toward the plate argues against a permanent, episode-long mechanical blockage, though the final pose could have differed materially (R0136, R0143, R0164).

- **Initial appliance confusion is real but insufficient as the main explanation.** The Planner initially referenced the left appliance, yet the VLA reached and opened the correct right-hand oven. No erroneous left-appliance coordinate was supplied to those VLA calls (R0211, R0182, R0119).

- **Cold-item mishandling is not established.** The first call’s tomato detection merits attention, but sampled imagery and every recorded progress check retain tomato and onion on the plate. Brief contact cannot be ruled out; sustained removal is unsupported (R0108–R0109, R0165).

- **Synchronization flags do not establish a synchronization fault.** Offline raw results mark `vla_desync` true after manual actions and false after VLA calls. Without its operational definition, this cannot demonstrate stale observations, explain the failure, or establish what the Planner knew (R0193, R0195, R0197, R0203).

## Final synthesis

The supported trajectory is **successful door opening, prolonged failure to acquire and transfer ingredients, successful positional repositioning, recurrence of oven-focused behavior, and a final approach-stage fallback failure**.

At every recorded checkpoint, bread and sausage remained unregistered in the toaster, while tomato and onion remained registered on the plate. Final task success was false (R0102, R0109, R0116, R0123, R0130, R0137, R0144, R0151, R0158, R0165–R0166). The images support that result; this is not merely an unexplained grading failure.

Narrowly supported avoidance measures are to treat capped skill returns as non-completion, explicitly check ingredient acquisition before continuing toward placement, and distinguish the final approach failure from grasp-quality problems. The evidence does **not** justify a specific collision fix, grasp-offset change, or claim that additional identical retries would succeed.