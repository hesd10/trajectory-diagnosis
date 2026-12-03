# N14 trajectory diagnosis

## Task and evidence limits

The task was to move the orange-juice cups from the preparation counter and place **one next to each plate** on the dining counter—not merely move both cups onto that counter (R0001).

The supplied images show two cups and two plates: a white plate and a red-rimmed plate. The record contains eight executions of the same full-task VLA skill, one explicit navigation call, localization queries, and state feedback through step 9.

Video timestamps and tool steps are separate timelines with no exact recorded alignment (R0002–R0003). Accordingly, the video intervals and tool steps below provide complementary evidence, not exact synchronization. The images are low-resolution; continuous depth, contact forces, and complete object poses are unavailable. Historical Planner statements are interpretations, not independent physical verification.

## Chronological process and findings

### 1. Initial inspection and localization

At video **0–3 s**, both cups are upright on the preparation counter near the knife block; the robot approaches the right-hand cup (R0004–R0006). Step-0 images independently show the two cups in reach (R0104–R0106).

The Planner inspected the scene and queried two groups of pixels. Back-projection returned valid coordinates near `(1.581, −0.530, 0.952)` and `(1.784, −0.509, 0.971)` (R0170–R0175). These establish successful coordinate queries, not independently verified object-center estimates. The ensuing VLA call received only the original task text; no localized coordinates appear in its arguments (R0176).

Initial grading reported `juice_on_table:false` and `success:false`, consistent with the unserved starting arrangement (R0102–R0103).

### 2. First cup: successful pickup and transport, but a visibly tilted placement

At approximately **4.5–7.55 s**, the gripper closes around the initially right-hand cup and lifts it. The other cup stays on the preparation counter (R0007–R0009). From roughly **9–18.1 s**, the robot carries that cup around the island toward the plates (R0010–R0016).

The first VLA execution, ending at **step 1**, reports contact and a current grasp of **`cup2`**, with a peak lift of 0.212 and substantial base displacement. The returned images show a cup still held at the dining counter (R0108, R0111–R0113). Thus, the first transported cup is supported as `cup2` by telemetry; its identity is not readable from appearance alone.

The Planner then localized both plates and issued another full-task skill call (R0178–R0182, R0211).

At **19.6–25.65 s**, the arm lowers the cup near the white plate and withdraws. Once exposed, the cup is visibly inclined beside the plate rather than upright (R0017–R0021). Occlusion during placement prevents a precise account of when that inclination developed.

By **step 2**, telemetry reports `cup2` no longer grasped, the gripper open, and `juice_on_table:true`; the robot has returned toward the remaining source cup (R0114–R0116, R0118–R0120). This is real transport and release progress, but not verified completion of a valid serving relationship.

**Grading caveat:** step 2 reports an x-distance of 0.5422 against a listed left/right threshold of 0.25, while the y-distance is only 0.0188 against 0.15. However, this is one reported cup–plate comparison, with `idx:1` and `best_candidate:0`; the record does not fully define candidate selection. It therefore cannot establish that the first cup is too far from the white plate merely because that displayed comparison fails (R0116).

### 3. Second cup: successful transport followed by placement on the red-rimmed plate

At **27.15–36.2 s**, the robot returns to the preparation counter, where one cup remains. It approaches and grasps that cup around **37.7–43.75 s**, then carries it back toward the dining counter (R0022–R0038).

At **step 3**, the skill reports a current grasp of **`cup1`**, contact, and a peak lift of 0.179. The images support a held second cup and show the first cup already near the white plate (R0122, R0125–R0126).

Around **55.8–60.3 s**, the robot lowers the second cup over the red-rimmed plate. By **60.3–61.8 s**, the gripper has withdrawn and the cup appears to rest on the plate’s right-hand area, not on clear countertop beside it (R0041–R0045). Later closer views support this relationship, particularly the step-8 image R0162.

At **step 4**, `cup1` is no longer grasped and the gripper is open; task success remains false (R0129–R0131). The Planner recognized release without success and chose to continue the same controller in hopes of correction (R0214).

This is the clearest observed task mismatch: **the second cup reaches the correct general destination but is released on a plate rather than next to it.**

### 4. Continued executions do not become corrective manipulation

After the second placement, the robot leaves the dining positions with an empty, open gripper. Video **63.35–98 s** shows travel around the island and preparation-counter area, including a relatively stationary view near the coffee machine around **88.95–92 s** (R0046–R0069).

The next two VLA executions, **steps 5 and 6**, report:

- No detected grasp and no grasp contact.
- Peak lifts of only 0.003 and 0.013.
- Base displacements of 2.920 and 3.829.
- Continued task failure (R0136–R0145).

The monitored cup and plate coordinates remain essentially unchanged, with score approximately 0.562 (R0137, R0144). Step-5 images also show both cups still at the dining counter (R0139–R0141).

The Planner first allowed another uninterrupted attempt, then explicitly recognized two calls without contact or placement progress (R0215–R0216). These were unsuccessful correction attempts, not additional successful serving operations.

### 5. Recovery attempt: partial approach and refreshed localization

The Planner changed strategy by requesting navigation toward the previously localized plate coordinates `(2.767, −3.185)` with tolerance 0.7 (R0217, R0192).

At **step 7**, navigation moved the base about 1.001 but returned **`ok:false`**, with final distance **1.789**, still outside tolerance. It also returned `stuck:false` (R0150). Therefore:

- The approach changed the viewpoint.
- It did **not** achieve the requested navigation goal.
- The result does not establish that the robot was physically immobilized.

The returned images brought the cups and plates back into view from the sink side (R0153–R0155). The Planner described a tilted cup and refreshed two cup-location estimates, both with valid back-projection results (R0218, R0194–R0197).

Video **99.5–111.6 s** similarly shows a prolonged, nearly unchanged sink-side view of the dining arrangement, without visible corrective grasping (R0070–R0078). The records do not establish which exact tool activity occupies that interval.

### 6. Two more VLA executions preserve the failure

After navigation and localization, the Planner issued two more calls with the **same original full-task prompt**, rather than a recorded placement-specific command (R0198, R0200).

At **steps 8 and 9**, both calls again report no detected grasp or grasp contact, open grippers, and substantial base displacement. The monitored arrangement and task score remain essentially unchanged (R0157–R0159, R0164–R0166).

The step-8 images clearly expose the cup on the red-rimmed plate (R0160, R0162). The Planner now explicitly identifies “on the plate rather than beside it,” but the next execution still does not manipulate it (R0219).

Video **123.65–128.15 s** shows both cups still at their dining positions, followed by another departure toward the preparation appliances through **143.25 s** (R0086–R0099). The final step-9 images likewise place the robot near the oven/microwave area, away from corrective work (R0167–R0169).

### 7. Recorded termination

The Planner saved a report and finished with status **`stuck`** after eight VLA calls and one manual navigation call (R0202–R0205). This was a Planner termination decision, not a successful task completion or proof of mechanical immobilization.

The final task grading is explicitly **`success:false`** (R0166). There is no independent later verification.

## Explanations, competing evidence, and uncertainty

### Placement quality, not initial grasping, is the main observed breakdown

Both cups were visibly picked up, transported, and released at the dining counter. Grasp telemetry supports both transfers (R0108, R0122). The clearest defect is the second cup’s plate-overlapping placement; the first cup also appears tilted after release.

If the controller targeted the plate region instead of adjacent free countertop, that could explain the second placement. Alternatively, release pose, local geometry estimation, or contact during lowering could have produced the final relationship. The evidence does not resolve those mechanisms. There is no basis to assert a particular collision, spill, or grip slip.

### The persistent failure is lack of corrective engagement

After step 4, repeated skill executions move the base but do not establish new grasps or appreciably change the monitored arrangement. This supports a failure to transition from delivery into correction, rather than repeated failed lifts (R0136, R0143, R0157, R0164).

A controller continuation or task-phase-selection problem is plausible. However, its internal decisions and memory are unavailable. The Planner’s claims about preserving history and later “restarting” do not independently prove how VLA state was handled (R0209, R0218–R0219).

### Recovery changed visibility more than physical access

The explicit approach failed its distance criterion, so inadequate staging may have limited the subsequent attempt. Its target was the plate’s observed position, not an explicitly documented collision-free base staging point (R0181, R0192). That distinction could matter, but no path or collision evidence establishes why navigation stopped short.

Conversely, the next skill execution reached the dining side and produced a close view of the misplaced cup, yet still reported no grasp (R0156–R0157, R0160–R0162). Thus, poor visibility or the failed approach alone is not a sufficient demonstrated explanation.

### Tool completion, VLA execution, and grading remain distinct

Every VLA call returned `ok:true` but also **`status:"cap"`**, with 40 chunks and 320 applied steps. This indicates bounded execution, not successful completion of the requested task (R0108–R0164).

Likewise, valid localization does not prove that its results altered the VLA policy: the recorded skill arguments contain only the unchanged task prompt. The offline `vla_desync` flag changes after navigation, but subsequent skill results return it to false without recovery; its undocumented meaning does not support a desynchronization diagnosis (R0193, R0199, R0201).

Finally, the grader’s persistent false result is consistent with the visible misplacement, but the exact decisive predicate is unresolved. The reported candidate fields do not expose a complete two-cup/two-plate assignment or orientation test.

## Final synthesis

**Both cups were transported successfully, but the requested serving arrangement was not completed.** The first cup was left visibly tilted beside the white plate; the second was released on the red-rimmed plate. Subsequent full-task executions repeatedly traveled without corrective grasping. Navigation and refreshed localization improved observation but did not produce a successful correction.

The narrowly supported avoidance lesson is to distinguish **transport/release from valid placement**, and **viewpoint recovery from achieved staging**. After repeated no-contact executions with unchanged object relations, further identical full-task calls should not be treated as evidence of progress. The record supports checking the specific cup–plate relationship and navigation result before continuing; it does not establish which alternative manipulation would have succeeded.