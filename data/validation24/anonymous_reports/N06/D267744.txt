# N06 trajectory diagnosis

## Task and evidence limits

The task was to remove **both the carrot and sweet potato from the saucepan and place them on the counter plate**—not merely move the loaded saucepan near the plate (R0001).

The evidence includes tool-step observations, commands and feedback, historical Planner commentary, and sampled video frames spanning 0–149.85 seconds. Video seconds and tool steps have **no established exact alignment** (R0002–R0003). The account below therefore cites them separately. Contact forces, continuous depth and continuous wrist imagery are unavailable; grasp mechanics and some object contacts remain uncertain.

Historical Planner descriptions are interpretations, not ground truth. The final audit and `finish` result are also not independent verification.

## Chronological process and important findings

### 1. Initial inspection and approach

At step 0, the saucepan sits on the cooktop with two vegetable-shaped objects inside. The close view distinguishes a slender tapered piece and a broader piece, consistent with the task’s carrot and sweet potato; appearance alone does not securely establish every object identity (R0104–R0106). Neither vegetable is graded as on the plate (R0102–R0103).

The Planner inspected the scene, sampled depth-backed image points, queried the world map and read historical policy guidance before selecting the full-task skill (R0191–R0201). These operations supplied geometric information, but valid back-projections do not by themselves certify that a pixel belongs to a particular vegetable.

The first visible approach is directed toward the saucepan: the gripper descends and makes repeated close approaches over its interior during approximately **1.6–15.75 s** (R0005–R0014). This is relevant motion toward the source receptacle, but no isolated vegetable extraction is visible.

At **step 1**, the skill reports `grasp_detected:true` and `grasped:true`, alongside `grasp_contact:false` and `grasp_obj:null`. It ends at its execution cap, not at task success; both plate predicates remain false (R0108–R0110). The returned images still show the saucepan on the cooktop and vegetables within it (R0111–R0113). Consequently, the Planner’s “grasping progress” assessment was plausible but did **not** establish a vegetable grasp (R0246).

### 2. The saucepan moves, but the vegetables are not separated from it

The clearest early object displacement is movement of the **whole saucepan**. Around **17.35 s**, it is visibly raised or tilted; by **18.95 s**, its former cooktop position is exposed. Subsequent frames show it at the right-hand counter, near the plate (R0015–R0023, 17.35–29.95 s).

The tool-step evidence brackets this change between the step-1 and step-2 observations: the pan is on the cooktop at step 1 and on the right at step 2 (R0111, R0118–R0120). Thus, the final audit’s shorthand that the “initial skill” shifted the saucepan should not be read as proving that the first individual call completed that relocation (R0237).

Moving a loaded pan closer to the destination could have been preparatory behavior; the evidence does not establish that it was intrinsically an erroneous subgoal. Nevertheless, it did not satisfy the requested vegetable-to-plate relation. Later close imagery confirms both pieces remained inside the pan (R0147).

### 3. Repeated skill execution returns to the now-empty source location

After the relocation, the arm repeatedly approaches and withdraws over the exposed cooktop location rather than extracting food from the relocated pan. This pattern is visible around **31.55–64.65 s**, with the pan remaining at the right edge (R0024–R0045).

At **steps 2–4**, three full-body skill calls all end with:

- `status:"cap"` and `ok:true`;
- no detected terminal grasp or grasp contact;
- both vegetable-placement predicates false.

The endpoint images show the gripper over the empty cooktop, with wrist views centered on the red burner area (R0115–R0134). The red appearance is visually observable; it does not establish that the robot activated a burner.

The Planner initially treated the saucepan shift as continuing progress, then allowed another attempt after recognizing no contact or placement improvement. Only after step 4 did it explicitly identify repeated operation over the empty burner and choose re-staging (R0248–R0250). This separates the **Planner’s continuation decisions** from the **skill’s repeated source-location behavior**.

### 4. Re-staging changes the viewpoint, but navigation falls short

The Planner re-localized the right-hand saucepan, raised the gripper and navigated toward it (R0211–R0216).

The upward motion at **step 5** achieved approximately the requested 0.25 m lift, with a reported final error of about 3 mm (R0135–R0136). At **step 6**, navigation changed the base position and orientation, but returned `ok:false`: final distance was approximately **0.708 m**, outside the requested **0.6 m** tolerance after 300 steps. It reported `stuck:false`, so this was a failure to reach the requested tolerance, not a reported immobilization (R0142–R0143).

The changed view is apparent around **66.25–82 s** (R0046–R0056). Step-6 imagery clearly shows both vegetables inside the saucepan, adjacent to the decorated plate, with the handle extending across the plate region (R0146–R0148). This was useful recovery progress in visibility and proximity, but not in food placement.

The Planner then selected the arm-focused skill to limit base movement (R0253–R0254). Despite the new stance, **steps 7–8** again finish over the cooktop with no detected grasp and no placement progress (R0150–R0162). Video frames likewise show renewed departures toward the empty burner region during approximately **88.35–113.55 s** (R0060–R0076).

### 5. Localized fallback reaches the saucepan but does not confirm a vegetable grasp

After the two arm-focused attempts, the Planner chose a scripted fallback targeting what it identified as the carrot (R0256–R0258). New back-projections yielded a median position near **[3.274, −0.314, 0.962]**; one of the three samples was substantially displaced in position and height, indicating that the samples were not geometrically uniform (R0227–R0228). This alone does not prove incorrect localization.

At **step 9**, an open-gripper raised waypoint completed with approximately 1 cm endpoint error (R0164). At **step 10**, `scripted_grasp` returned `ok:true`, and the finger positions became intermediate between the preceding open configuration and full closure (R0170–R0171).

However, the returned images do not show a vegetable isolated in the fingers. The slender piece remains visible in the saucepan, and the pan’s orientation differs from the earlier view (R0175–R0176). Video around **116.75–121.45 s** also shows close interaction with, and apparent tilting of, the saucepan without a clearly separated vegetable (R0078–R0081). These observations support **receptacle disturbance or an unsuccessful extraction attempt**, but do not identify exactly what the fingers contacted.

Importantly, the Planner recognized this uncertainty rather than declaring a successful vegetable grasp (R0259).

### 6. Final skill continuations repeat the failure pattern

The Planner handed control back to the arm-focused skill and then allowed one final continuation (R0260). At **steps 11–12**, both calls again hit their caps, report no grasp, and leave both plate predicates false (R0178–R0187).

The arm returns toward the cooktop while the loaded saucepan remains beside or visually overlapping the plate. Final close views show both vegetable-shaped pieces still inside it (R0181–R0190). The same separation between arm activity and the loaded saucepan persists through the final video frames, approximately **132.5–149.85 s** (R0088–R0099).

The Planner ends the run as `stuck` and saves an audit (R0237–R0240, R0261). This ending is consistent with the observations and grading, but adds no separate physical verification.

## Explanations, competing evidence and unresolved issues

### Persistent targeting of the former source location is the strongest supported failure pattern

Repeated returns to the empty cooktop occur after pan relocation, after base re-staging, and after the scripted approach. This supports a behavioral diagnosis of **failure to redirect extraction behavior to the relocated contents**.

Conditionally, the skill may have retained an outdated spatial target or favored a learned stove-centered action sequence. Neither internal mechanism is observable. Visual ambiguity, occlusion or difficulty interpreting the changed pan–plate arrangement could also contribute. The recurrence after re-staging makes simple initial distance or poor viewpoint an incomplete explanation.

### Grasp acquisition and object selection remain unresolved

The whole-pan movement and later pan disturbance are compatible with contact on the receptacle rather than secure vegetable acquisition. They do not prove a specific rim, handle or finger collision.

The first skill’s positive grasp flags are counterbalanced by its missing object identity and negative contact flag (R0108). Likewise, the scripted grasp’s `ok:true` and partial finger closure cannot identify a held object. The images provide stronger evidence that extraction remained incomplete than the tool labels provide for a successful grasp.

### Tool completion was not task completion

All eight VLA calls ended at their configured **40-chunk/320-action-step cap**. Their `ok:true` values indicate successful execution reporting, not achieved placement (R0108, R0115, R0122, R0129, R0150, R0157, R0178, R0185). Terminal negative grasp flags also cannot rule out brief earlier contact within a call.

Offline `vla_desync` values change around analytic motions and subsequent skill calls, but their semantics are not supplied. They cannot establish a synchronization defect or explain the failure causally (R0214, R0216, R0224, R0230–R0236).

## Final synthesis

This run achieved **loaded-saucepan relocation and useful re-staging**, but never demonstrated extraction and placement of either vegetable. Its defining process failure was repeated arm activity at the vacated cooktop location, persisting despite a changed stance and a localized fallback. Both plate predicates remained false at every recorded step; final imagery supports that both vegetables remained in the saucepan.

The narrowly supported avoidance lessons are to distinguish **moving the container from transferring its contents**, require object-specific evidence before accepting a grasp, and avoid treating capped calls as productive continuation once repeated observations show unchanged placement and targeting of an empty location. The evidence does not justify a particular replacement grasp geometry or a definitive controller-level root cause.