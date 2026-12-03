# N15 trajectory diagnosis

## Task and evidence limits

The task was to place the **fork directly left of the plate, then the spoon directly right of it** (R0001).

The supplied evidence includes sampled frames from a 161-second agent-view recording, tool-step images, robot states, skill feedback, benchmark predicates, and historical Planner commentary. Video seconds and tool steps **cannot be aligned exactly** (R0002–R0003). Below, they provide complementary evidence—not synchronized timestamps.

The images support broad motion and placement observations, but not precise contact mechanics. Continuous wrist views, force measurements, and full scene states are unavailable. Historical Planner explanations are treated as claims; offline records are not assumed to have been Planner-visible.

## Chronological process and important findings

### 1. Inspection and localization

Initially, two loose utensils lie on the source counter: a silver-headed, brown-handled fork and a dark spoon. The plate is outside the initial camera view (R0004, 0.0 s; R0104–R0106, step 0). Benchmark coordinates put both utensils roughly 3.7 coordinate units away from the plate along the y-axis; neither satisfies its destination-table predicate (R0102). This does **not** mean the utensils lack physical support: they visibly rest on the source counter.

The Planner inspected the scene and requested two three-point back-projections. Both returned valid coordinates, consistent with the two utensil locations (R0184–R0189). It then dispatched the complete task instruction to `rldx_skill`, rather than issuing separate grasp, navigation, and placement commands (R0190; R0220–R0221). The record does not establish whether the projected coordinates influenced the skill internally.

### 2. Fork acquisition and transport succeeded

At approximately **1.7–6.8 s**, the gripper lowers toward the fork and lifts it; the spoon remains on the source counter (R0005–R0008). The robot then carries the fork through the kitchen and around the peninsula toward the seating side (R0009–R0025, 8.45–35.6 s).

At tool steps **1 and 2**, the skill reports fork contact and a current grasp, corroborated by the returned close-up images (R0108, R0115; R0112, R0119). These are separate capped skill executions, each applying 320 action steps. The Planner continued the same full-task prompt after each return (R0190–R0194; R0223–R0224).

The sampled views change relatively little around **15.25–22.0 s**, but subsequent navigation proceeds (R0013–R0024). This supports a temporary slow-motion or near-stationary interval, not a demonstrated collision or persistent navigation failure. Likewise, the large reported `base_drift` values accompany deliberate transport and do not independently establish unintended drift.

### 3. Fork placement was correct and remained intact

Around **37.25–42.35 s**, the arm lowers at the destination surface and withdraws, leaving the fork behind. At **44.05 s**, the fork is visibly beside the plate on its image-left side (R0026–R0030).

At **step 3**, benchmark feedback changes to:

- `fork_left=true`
- `fork_on_table=true`
- fork–plate coordinate separations approximately **0.209 laterally** and **0.021 forward**

The gripper is open and no longer reports a current grasp (R0121–R0123). Together, these observations support successful fork delivery and release—not merely a successful tool return.

The Planner recognized this progress and continued toward spoon retrieval (R0225). The fork’s placement remains essentially unchanged through the final recorded step (R0179).

### 4. Spoon acquisition and transport also succeeded

The robot returns to the source counter around **45.75–54.2 s**, lowers toward the remaining spoon, and lifts away around **55.9–59.3 s** (R0031–R0039).

At **step 4**, feedback identifies the held object as the spoon, with contact and grasp reported true; a close-up shows the spoon held in front of the robot (R0129, R0133). The fork remains correctly placed (R0130).

The robot transports the spoon back toward the plate during approximately **61.0–77.95 s** (R0040–R0050). At **step 5**, the spoon is still held near the plate (R0136; R0139–R0141). Its x-coordinate, **1.7765**, is already on the same side of the plate’s **1.9741** coordinate as the correctly placed fork; its forward separation is **0.1684** (R0137).

That is evidence of a left-side approach, **not yet a completed placement error**: the spoon remained in the gripper and could still have been repositioned. The Planner’s statement that it would continue “to place it on the right side” expresses intent, not an observed right-side placement (R0227).

### 5. The decisive error was spoon placement beside the fork

At approximately **79.65–83.0 s**, the arm lowers near the fork and plate. After withdrawal, frames at **84.7–86.4 s** show both utensils together on the plate’s image-left side (R0051–R0055).

At **step 6**, the spoon is no longer held and is graded as on the destination table, but **not on the right**:

| Object | Position relative to plate | Recorded predicate |
|---|---|---|
| Fork | x offset ≈ −0.209; y offset ≈ −0.021 | `fork_left=true` |
| Spoon | x offset ≈ −0.170; y offset ≈ −0.021 | `spoon_right=false` |

Both on-table predicates are true; overall success remains false (R0143–R0145). The spoon lies between the fork and plate in the recorded x-coordinates, rather than across the plate from the fork.

Thus, the central failure is **wrong-side placement after successful acquisition and transport**, not failure to find or carry the spoon. The exact release instant and the first internal targeting error are not recoverable from these samples.

### 6. Recovery repeatedly acted at the source counter instead of correcting the spoon

After depositing the spoon, the robot leaves the plate and returns toward the source area (R0055–R0062, 86.4–98.25 s). The Planner correctly acknowledges the wrong-side placement, then tries further executions of the unchanged full-task prompt (R0228–R0229).

At **steps 7 and 8**, both calls report no detected grasp and no grasp contact. Utensil coordinates and task predicates remain unchanged (R0150–R0159). In the video, the robot makes grasp-like arm motions over an area without either target utensil, notably around **99.95–108.45 s**, followed by local repositioning (R0063–R0079).

The Planner then attempts a limited recovery intervention:

1. A `move_base` command requests a small turn for 20 steps.
2. The base orientation changes, with about **0.059** horizontal translation.
3. A floor-height map query returns four clusters.
4. The same full-task skill is invoked twice more.

These operations are documented at **step 9 and subsequent stream lines** (R0163–R0165; R0206–R0212). The floor query does not localize the tabletop spoon: it explicitly selects heights from **0 to 0.12** (R0208–R0209).

At **steps 10 and 11**, neither skill execution reports a detected grasp, and neither changes the utensil placements (R0171–R0180). Later video samples again show empty-counter arm motions and nearby repositioning, without a visible return to the plate (R0082–R0099, 132.15–160.95 s).

The Planner ultimately saves a report and finishes with status `stuck` (R0214–R0217; R0235). That is a reporting decision, not an additional physical verification stage.

## Explanations, competing evidence, and unresolved issues

### Wrong-side targeting is supported; its mechanism is not established

The spoon’s held position at step 5, subsequent placement beside the fork, and final coordinates support a spatial-targeting error. **If** the skill reused the fork’s placement region or confused the relevant left/right frame, that could explain the outcome.

However, there is no internal target representation or action-level reasoning to establish either mechanism. A local placement-control error is another possibility. A transport drop is less consistent with the maintained grasp through step 5 and the visible lowering-and-withdrawal sequence, although small contact-induced motion during release cannot be excluded.

The evidence does not suggest a simple object-identity swap: the acquisition sequence, close-ups, and grasp labels consistently distinguish fork from spoon (R0112, R0129, R0133–R0140).

### Recovery failed to address the object’s new location

The later behavior is consistent with **repeating source-area acquisition behavior after both utensils had already moved**. That interpretation is supported by empty-counter motions, no detected grasps, and invariant destination coordinates.

Possible causes include failure to update the task phase, poor localization of the relocated spoon, or full-task prompting that elicited another acquisition sequence. None is uniquely established. Importantly, the Planner itself recognized the spoon’s wrong-side location; failure to notice the task error is therefore not a sufficient explanation (R0228–R0230).

The small base turn did not produce an effective return to the destination. It also does not demonstrate that a stronger relocation would have succeeded.

### Tool completion, skill behavior, and grading remained distinct

Every recorded `rldx_skill` execution returned `ok=true` but **`status="cap"`**, with 40 chunks and 320 applied actions. These fields document bounded execution, not task completion. Individual calls could encompass several physical operations—for example, step 6 includes spoon release and substantial departure from the plate (R0143–R0144).

Later `peak_lift` values cannot establish object lifting when the same calls report no detected grasp and object positions remain unchanged (R0150–R0151; R0171–R0172).

The Planner claimed that VLA history had reset after re-staging (R0233). The raw record shows `vla_desync=true` after the base move and false after subsequent skill execution, but does not independently expose or verify the claimed reset mechanism (R0207, R0211). Desynchronization is therefore not an established cause of either failure.

## Final synthesis

The robot successfully completed the fork placement and successfully acquired and transported the spoon. It then **released the spoon on the fork’s side of the plate**. Four subsequent full-task skill calls, separated by a small base turn and floor-map query, failed to reacquire or move it. Final feedback preserves the correct fork placement, the incorrect spoon placement, and `success=false` (R0179–R0180).

The narrowly supported avoidance lesson is to distinguish **delivery from correct relational placement**, and to check whether recovery actually reaches the relocated object before repeating the same full-task execution. The record supports those checks, but not a guaranteed corrective motion or a specific underlying controller repair.