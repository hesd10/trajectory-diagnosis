# N24 trajectory diagnosis

## Task and evidence limits

The task was to move **both eggs from the plate into the saucepan described as containing boiling water** (R0001). Initially, two eggs are visible on the plate beside the stove; benchmark feedback places the saucepan on its burner and neither egg in it (R0102, R0104–R0106).

This diagnosis uses the supplied images, tool records, feedback and historical Planner statements only:

- Video seconds and tool steps have **no established exact correspondence** (R0002–R0003).
- The supplied video samples are low-resolution and frequently occluded by the arm. Continuous wrist imagery, contact forces and complete object trajectories are unavailable.
- The visual eggs cannot reliably be assigned `egg1`/`egg2` identities independently of tool feedback.
- Water is visible, but its boiling condition is not independently established by these images.
- Planner statements describe its interpretations and decisions, not ground truth. Offline-only fields are not automatically evidence of what it knew.

## Chronological process and important findings

### 1. Initial inspection and delegation

The Planner inspected the scene and requested three groups of pixel back-projections. Two groups returned points around countertop height, approximately \(z=0.96–0.97\); the third returned approximately \(z=1.42\), but the sampled surface’s identity is not established by the coordinates alone (R0156–R0163, step 0).

The Planner judged the eggs reachable, noted that the arm obscured the saucepan, and delegated the complete task to `rldx_skill` rather than issuing individual grasp-and-place commands (R0186–R0187, R0164). These localization requests were observations; the record does not show their coordinates being passed as explicit grasp targets.

### 2. Early plate manipulation: attempted acquisition, no completed placement

At approximately **0–5.1 s**, the gripper descends toward the two eggs and remains close to the plate. It withdraws around **6.15–8.15 s**, then returns for further close-range manipulation around **9.2–19.4 s** (R0004–R0023).

Only one egg is readily distinguishable on the plate in some images after the first withdrawal. This suggests an early change in object disposition, but occlusion prevents identifying a drop or its exact onset (R0010–R0012).

At the end of the **first skill call, step 1**:

- The tool reports `grasp_detected=true`, `grasp_obj="egg2"`.
- It reports no current grasp/contact: `grasped=false`, `grasp_contact=false`.
- Neither egg is graded as in the saucepan.
- The close plate image shows one clearly visible egg (R0108–R0112).

Thus, the call registered an egg-related grasp event but did not establish successful transfer or retention. The other egg’s location was unresolved. The Planner acknowledged that neither egg had reached the pot and continued the same prompt, stating an intention to preserve motion history; that claimed history preservation is not independently verified (R0189, R0166).

### 3. One successful transfer, with the other egg unaccounted for

At approximately **20.45–29.65 s**, the arm leaves the now apparently empty plate, moves across the stove, lowers toward the saucepan and withdraws. This is consistent with a transfer sequence, although the small object and release are not continuously visible (R0024–R0033).

The stronger placement evidence is the **step-2** feedback: `egg1_in_pot` becomes true, while `egg2_in_pot` remains false. The second skill call also reports a detected grasp associated with `egg1`, but no retained grasp at its endpoint (R0115–R0117). Its accompanying plate image is clearly empty (R0119).

This is genuine partial progress, but also an important discrepancy: **the source plate is empty while only one egg is accounted for in the destination**. The Planner nevertheless describes the next operation as transferring the second egg and invokes the same task again (R0190, R0168). The empty-plate image was historically delivered, although the record does not establish whether the Planner noticed its significance at that point.

### 4. Repeated manipulation of the empty source area

The video shows a prolonged return-to-plate pattern:

- **31.65–40.85 s:** approach, low hovering/manipulation, then withdrawal.
- **43.95–50.05 s:** another similar cycle.
- **54.15–60.25 s:** another return and withdrawal.

The gripper repeatedly approaches the plate without a clearly visible egg acquisition (R0035–R0044, R0047–R0053, R0057–R0063). The plate also appears to shift under these interactions; the images do not establish the exact contact responsible.

In the tool sequence, **steps 3 and 4** both report no detected grasp, no grasped object and no current grasp contact. Egg-placement feedback remains unchanged: only `egg1` is in the pot (R0122–R0124, R0129–R0131). These are executions with no demonstrated task progress, not successful second-egg transfers.

After step 3, the Planner grants another uninterrupted attempt. After step 4, it explicitly recognizes that the plate appears empty and reports a small white object near the counter edge in the wrist view (R0191–R0192).

### 5. Suspected floor egg and a bounded arm reposition

At **step 4**, the supplied image shows a small white object near the stove/cabinet boundary, below the countertop region (R0133). The Planner requests wrist-camera back-projection. Three nearby samples return consistent heights of approximately **0.047–0.048 m**, with median position approximately \([0.700,-2.073,0.048]\) (R0172–R0173).

This supports the presence of a low-lying object. Together with the empty plate and missing second placement, it makes a fallen egg plausible. However, `valid=true` establishes a returned geometric sample, **not semantic identification as `egg2`**.

The Planner interprets it as consistent with a fallen egg and commands an arm displacement of \([0.15,0,0.05]\) (R0193, R0174). At **step 5**, `move_delta` finishes approximately 0.009 m from its requested target, with no task-progress change (R0136–R0138). A subsequent image again shows the white object on the floor beside the cabinet (R0140).

This was an arm restage, not a floor-object retrieval. Its successful execution does not establish recovery.

### 6. Recovery attempts repeat the failure pattern

The Planner then issues two further calls with the **unchanged full-task instruction**, despite now suspecting that the remaining egg is no longer on the plate (R0176, R0178, R0194–R0195).

Late video samples show continued plate-directed movements around **68.45–90.9 s**, followed by movement toward the saucepan around **92.95–97.05 s**. No second egg is visibly carried (R0071–R0099).

At **steps 6 and 7**, neither call reports a detected grasp or held object, and `egg2_in_pot` remains false (R0143–R0145, R0150–R0152). The final gripper is nearly closed, but closure alone is not evidence of possession. The final close saucepan image shows one egg, corroborating partial completion (R0154).

The final benchmark state is:

| Condition | Final value |
|---|---|
| `egg1_in_pot` | true |
| `egg2_in_pot` | false |
| `saucepan_on_burner` | true |
| `gripper_far` | false |
| Task success | false |

These are recorded at step 7, not in a later verification stage (R0151–R0152). The Planner subsequently saves a report and finishes as `stuck`; those actions document the outcome rather than independently verify it (R0180–R0183, R0196).

## Explanations, competing evidence and unresolved issues

### Likely loss of the second egg, but no established loss mechanism

A floor-loss interpretation is supported by the early reduction to one visible plate egg, the later empty plate, persistent absence of `egg2` from the saucepan, and the low-lying white object (R0112, R0119, R0133, R0140, R0173).

**If that object is the missing egg**, it could have slipped during an attempted grasp or been pushed or rolled off during manipulation. The records cannot distinguish these possibilities. There is no clear falling trajectory, force measurement or object-pose history. In particular, recognizing the floor object after step 4 does **not** establish that the fall occurred during step 4. The step-1 images already raise an accounting concern.

### Recovery appears mismatched to the changed scene

Once the plate was empty, repeated plate-directed actions could not acquire an egg there. If the remaining egg was on the floor, the unchanged instruction’s “from the plate” premise no longer matched the scene. The repeated motions and absent grasp detections support ineffective adaptation (R0119, R0122, R0129, R0143, R0150).

Nevertheless, the skill’s internal perception and control state are unavailable. The evidence does not distinguish an incorrect object estimate, a learned repetitive action pattern, limited floor-retrieval capability or another control limitation. The restage changed the arm pose but produced no demonstrated recovery.

### Tool completion and task success diverged throughout

All six VLA calls returned `ok=true` while ending at `status="cap"`: 40 chunks and 320 applied action steps each (R0108, R0115, R0122, R0129, R0143, R0150). These fields indicate bounded executions completed, not that the requested task succeeded.

Likewise:

- An earlier `grasp_detected` event does not imply a secure endpoint hold.
- `peak_lift` does not, by itself, prove that an egg was lifted.
- Lack of reported grasp contact does not exclude incidental contact with the plate or another surface.

The larger base displacement during step 2 coincides with successful partial transfer; later failures persist with very small reported drift. Base drift therefore is not established as the cause (R0115, R0122, R0129, R0143, R0150). Offline `vla_desync` flags also do not establish a causal fault or prove a particular reset mechanism (R0157, R0175, R0177).

## Final synthesis

The run achieved **one verified egg placement**, then persisted in unsuccessful source-area manipulation after the plate was empty. A missing egg was plausibly localized on the floor, but its identity, loss time and loss mechanism remain unresolved. An arm restage and two further full-task calls produced no second placement; the saucepan remained on its burner, and the final gripper-clearance condition was also unmet.

The narrowly supported avoidance lesson is to reconcile an **empty source with an incomplete destination count** before treating repeated source-directed motions as progress. Confirming the displaced object’s identity and location would be necessary before choosing a recovery strategy. These records do not support a specific floor-grasp maneuver or a proven remedy for the original loss.