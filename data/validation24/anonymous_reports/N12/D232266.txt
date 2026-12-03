# N12 trajectory diagnosis

## Task and evidence limits

The task was to place **the bowl containing cake and the separate cupcake onto the tray** (R0001). The bowl—not just its cake—therefore needed to reach the tray.

The evidence includes sampled video frames, tool-step camera images, robot states, tool feedback, and historical Planner commentary. Video seconds and tool steps are **not exactly aligned** (R0002–R0003); the chronology below uses each independently. The video begins from a recorded state, not a guaranteed reset frame. Missing continuous wrist/depth/contact evidence limits conclusions about grasp mechanics, precise support relationships, and why the policy stopped making progress.

**Observed outcome:** the cupcake reached the tray, but the cake bowl was moved only beside it. Subsequent retries and two repositioning interventions did not complete the bowl placement. This agrees with the final unsuccessful grading, rather than relying solely on the Planner’s “stuck” report.

## Chronological process and important findings

### 1. Approach successfully exposed the work area

Initially, the robot faced the stove, with the desserts outside the supplied views (R0104–R0106, step 0; R0004–R0006, 0–3 s). The Planner chose a full-body task skill to find and approach them (R0217; R0179).

By approximately **5.95–7.45 s**, the scene clearly contained:

- a rectangular, gold-rimmed tray;
- a small brown cupcake on the counter in front of it;
- a blue-gray patterned bowl containing a rectangular cake portion, to the tray’s right near the knife block.

These identities and relations are visible in R0008–R0009 and clarified by the close-up bowl image at step 1 (R0112). The orange/red feature on the tray is not evidence of another task object.

The first skill reported substantial base movement (`base_drift: 1.175`), consistent with the successful approach (R0108, step 1). This was genuine progress in access and visibility.

### 2. The bowl was handled, but released outside the tray

At approximately **10.4–14.9 s**, the gripper approached the bowl’s rim, and the bowl moved leftward with it toward the tray. The images are consistent with a short lift and transport. By **16.35–17.85 s**, the gripper had withdrawn while the bowl remained on the counter immediately behind/right of the tray, with the cake still inside (R0011–R0016).

This is the first important incomplete operation: **the bowl changed position, but did not achieve the required destination relationship**. Step-1 images independently show it beside the tray, while the cupcake remains outside (R0111–R0113).

The corresponding early skill feedback identifies `dessert1_container` as the detected grasp object and reports `peak_lift: 0.112`, but ends with `grasped: false` and `grasp_contact: false` (R0108). The object label is consistent with the visible cake bowl. These fields support an earlier grasp followed by release; they do not establish whether release was intentional, premature, or caused by loss of grip.

The Planner described this as bowl contact and elected to continue after localizing the objects (R0219–R0220; R0181–R0186). Its claim that all targets were “within reach” was an interpretation, not a demonstrated feasible bowl-placement trajectory.

### 3. The cupcake transfer succeeded visibly

During approximately **20.85–28.25 s**, the robot repositioned toward the cupcake and lowered its gripper around it. At **29.75–34.2 s**, the cupcake appears within the tray boundary as the gripper withdraws (R0018–R0027).

Step-2 images provide particularly strong confirmation: the cupcake is upright on the tray, and the cake remains inside the separate bowl beside it (R0118–R0120). The second full-body skill reported a detected grasp of `dessert2`, consistent with the cupcake, and no retained grasp at the endpoint (R0115).

Thus, this was **partial task success**, not merely an attempted grasp. However, `sweets_on_tray` and overall `success` remained false at step 2 because the full arrangement was still incomplete (R0116–R0117). The Planner correctly identified the remaining bowl-placement requirement (R0221).

### 4. Further full-body calls did not resume bowl manipulation

The Planner issued two more full-task calls, first to continue the task and then to give it another uninterrupted attempt (R0189, R0191; R0221–R0222).

At steps **3 and 4**, both calls reported:

- no detected grasp;
- no endpoint grasp contact or held object;
- `status: "cap"` after 40 chunks and 320 applied steps.

Their base drift was 0.291 and 0.254 respectively (R0122, R0129). The step images preserve the same incomplete arrangement (R0125–R0127, R0132–R0134).

In the video, approximately **35.7–64 s** shows viewpoint/base shifts and a withdrawn arm, but no visible renewed bowl transfer (R0028–R0047). This identifies the persistent stall after cupcake placement; it does not reveal the exact internal onset of that behavior.

The step-3 `peak_lift: 0.147` should not be read as another successful object lift: no grasp was detected, and the images do not show a new bowl transfer (R0122). The metric’s precise semantics are not supplied.

### 5. Arm repositioning succeeded geometrically, but did not restore progress

After the two unproductive calls, the Planner localized the bowl again and chose a bounded free-space arm repositioning (R0223–R0225). The back-projected median was approximately **(1.819, −0.262, 0.976)** (R0194).

The `move_to` call targeted **(1.945, −0.505, 1.170)** and ended about **0.006 m** from that target (R0136, step 5). The supplied images show the arm nearer the bowl and a clear close-up of the cake still inside it (R0139–R0141). This establishes successful execution of the requested positional move—not a grasp-ready pose or successful manipulation.

Two `rldx_arm` calls followed. Both exhausted their configured caps without detecting a grasp (R0143, R0150, steps 6–7). The first endpoint shows the arm withdrawn again (R0146–R0148), consistent with the Planner’s observation in R0226.

The video separately shows a brief approach near **65.45 s**, followed by withdrawal by **66.95–68.45 s**, then a prolonged unchanged object arrangement through approximately **96.7 s** (R0048–R0069). This resembles the recorded recovery attempt, but an exact tool-to-video assignment is unavailable.

### 6. Base repositioning also failed to restore bowl engagement

The Planner next re-localized the bowl and requested navigation toward its center with a **0.6 m tolerance** (R0227–R0229; R0201–R0203).

The navigation tool returned `ok: true`, with final distance **0.5998 m**, just inside that tolerance, and reported movement of **0.0882 m** from its own start position (R0157, step 8). It therefore satisfied its navigation criterion. That criterion did not establish manipulator reachability, rim accessibility, or an appropriate grasp orientation.

There is a small accounting inconsistency: the navigation tool’s reported start position differs from the preceding step-7 robot position (R0149 versus R0157). Without intermediate states, its movement figure should not be treated as the complete step-to-step displacement.

Updated views and localization still placed the bowl beside the tray (R0160–R0162; R0206). Two final arm-only calls again returned no detected grasp and reached their caps (R0164, R0171, steps 9–10). The video shows a viewpoint change around **98.2–101.2 s**, followed by no visible object-placement progress through **141.35 s** (R0070–R0099).

### 7. The run ended without physical recovery

Final step images show the cupcake on the tray and the bowl, still containing cake, beside it (R0174–R0176). Final grading remains:

- `sweets_on_tray: false`
- `success: false`

(R0172–R0173).

The Planner saved a report and finished as `stuck` (R0211–R0214, R0232). Those operations document its conclusion; they are not an independent later verification stage.

## Explanations, competing evidence, and unresolved issues

### Bowl-placement error: supported; release mechanism: unresolved

The early bowl transport ended outside the tray. **If** the controller intended to release over the tray, inaccurate destination estimation or insufficient transport could explain the result. Alternatively, the bowl may have slipped or been released early.

The relatively orderly visible lowering, upright bowl, and retained cake weigh against claiming a dramatic drop or collision. There is no supplied force history or sufficiently detailed continuous wrist view to distinguish these mechanisms (R0011–R0016; R0108).

### Later failure was failure to re-engage, not repeated failed lifts

The six subsequent VLA calls—steps 3, 4, 6, 7, 9, and 10—reported no detected grasp. Their images show the unresolved bowl relationship rather than repeated transport-and-drop cycles (R0122, R0129, R0143, R0150, R0164, R0171).

**If** the learned policy had entered a completion-like or inactive behavior after handling both objects, that could explain withdrawal and repeated inactivity. However, no internal policy state or completion belief is available. It would be unjustified to assert that the VLA “thought the task was done.”

### Reach or visibility limitations remain possible, but are insufficient alone

A difficult bowl-rim approach or unfavorable base/arm geometry could have inhibited re-engagement. The Planner’s “within reach” claims do not rule that out (R0220, R0230).

Counterevidence is significant: the robot handled the bowl earlier, later close-up views exposed it clearly, and both arm and base poses were changed without recovery (R0112, R0140, R0161). Thus, the evidence does not support a simple conclusion that the bowl was unseen or categorically unreachable.

### Tool, execution, Planner, and grading outcomes differ

- **Planner:** repeatedly requested the complete task, then changed arm and base staging. It did not issue a bowl-specific manipulation prompt. Its statement that another attempt was “required” is only historical commentary, not proof of an applicable constraint (R0226).
- **Individual VLA executions:** eight separate calls ran—four full-body and four arm-only. Every call reached `status: "cap"`; none returned verified full-task completion.
- **Tool behavior:** `ok: true` indicates execution without a reported tool failure. The arm and navigation primitives met their own geometric criteria.
- **Task grading:** remained false despite visible cupcake progress.

All VLA calls preserved the supplied full-task prompt (`prompt_overridden: false`). No explicit tool error explains the stall. Offline `vla_desync` flags occur initially and after manual motions, but return false after VLA calls; without their definition, they do not establish stale observations or causation (R0178, R0196, R0198, R0204, R0208).

## Final synthesis

This run achieved approach, bowl relocation, and cupcake placement. Its central failure was **an incomplete bowl placement followed by persistent failure to re-engage that bowl**. Arm and base repositioning changed robot geometry but did not restore manipulation. The final failure label is consistent with the physical evidence, while the underlying policy or release mechanism remains unresolved.

Narrowly supported follow-up would be to verify each object’s destination relationship after release and use repeated no-grasp, no-placement outcomes as a reason to reassess rather than merely repeat the same request. The record does **not** establish a particular corrective grasp, pose, or policy modification that would succeed.