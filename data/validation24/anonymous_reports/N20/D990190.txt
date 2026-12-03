# N20 trajectory diagnosis

## Task and evidence limits

The task was to rinse both carrots **in the colander under running water**, then leave the loaded colander on the counter beside the stove—not to steam them yet (R0001).

The evidence comprises sampled video frames across 322.5 seconds, step-indexed images and robot/tool feedback, benchmark predicates, and historical Planner commentary. Video seconds and tool steps are **not exactly aligned**; references below describe their respective sequences without assuming a frame-to-call mapping (R0002–R0003). Contact forces, continuous depth and wrist video, and the wash predicate’s implementation are unavailable. Historical summaries are claims to assess, not independent verification.

**Overall finding:** The robot made meaningful manipulation progress, including returning one carrot to the colander, moving that colander into the sink, and later retrieving the loose carrot. However, it never restored both carrots’ containment at a recorded endpoint, washing did not complete, and stove-side placement was never reached.

## Chronological process and important findings

### 1. Initial setup was favorable; the first manipulation lost containment

At step 0, both carrots were visibly inside a perforated, two-handled colander on the counter immediately beside the sink. A rendered water stream was already visible in the initial agent view. Thus, the record does not support attributing water activation to a later robot action (R0104–R0106; video R0004, 0.0 s). Benchmark feedback agreed that both vegetables were contained, the colander was on the counter but not near the stove, and washing had not accrued (R0102).

The Planner inspected the scene, requested depth back-projections, read historical policy memory, and dispatched the full task to `rldx_skill` (R0268–R0276; R0332–R0333). The depth results supplied coordinates, but did not independently label the sampled surfaces as particular objects.

The first important regression was early:

- At **10.2 s**, a carrot is visibly lying on the counter in front of the colander after the gripper’s earlier approach; the sampled images do not expose the precise release or displacement mechanism (R0005–R0008, 3.4–13.6 s).
- At **step 1**, `veggie1_in_colander` changed from true to false. The skill reported a detected grasp involving `vegetable1`, but no terminal grasp/contact and an open gripper (R0108–R0109).
- The step image independently shows the loose carrot (R0111).

This was a real loss of a useful starting relation, not merely a false overall success flag. The Planner recognized the carrot outside the colander but chose an identical continuation to preserve interaction history (R0335).

### 2. The second carrot was carried separately to the sink, then returned

At steps 2–5, the skill reported holding `vegetable2`. Its containment predicate remained true at step 2, then became false at step 3 as the carrot was lifted clear (R0115–R0123). That is not inherently contradictory: being grasped and still geometrically inside a receptacle can overlap.

Step 4 included a substantial base displacement, reported as `base_drift: 0.321`, while the carrot remained grasped (R0128–R0129). The wrist image shows the held carrot at the running-water stream, while the colander remained on the counter (R0132–R0134). Video independently shows the robot shifting toward the sink and working there around **50.9–78.05 s** (R0019–R0027).

This was physical transport toward the rinse area, but not the requested loaded-colander rinse. Washing remained at zero through this phase (R0130, R0137).

The skill subsequently brought the carrot back to the colander. By step 6, the gripper was open, `veggie2_in_colander` was true again, and the wrist image showed the carrot inside (R0143–R0147). This was a genuine partial recovery. The first carrot remained outside.

### 3. Repeated colander handling eventually achieved sink placement

The next phase involved repeated approaches, grasping, lifting or shifting, and release around the colander:

- Step 7 reported no detected grasp and no task-predicate improvement (R0150–R0151).
- Step 8 reported a colander grasp detected during the call, but no terminal hold (R0157).
- Step 9 ended with a reported colander grasp (R0164).
- Step 10 again ended released, with the colander still classified on the counter (R0171–R0172).

Video shows repeated arm motions around the counter-side colander over roughly **101.85–159.55 s**, with the loose carrot still nearby (R0034–R0051). Occlusion prevents reconstructing every contact. The tool’s `peak_lift` values alone should not be treated as measured object displacement.

Progress became clearer at step 11: the colander was reported grasped, its counter predicate became false, and images showed it held over the sink with one carrot inside (R0178–R0183). Video shows the colander raised around **162.9 s**, carried over the sink by **166.3 s**, and lowered thereafter (R0052–R0060).

At step 12, the gripper had released it. Images show the colander resting low and tilted in the sink, with one carrot inside and the other still on the counter (R0185–R0190). By **193.45 s**, this arrangement is also visible in the video (R0061). Moving off the counter here was an intermediate transport step, not itself a failure; the unresolved problems were the missing carrot and zero wash progress.

### 4. A prolonged pause prompted a localized recovery attempt

Steps 13 and 14 reported no detected grasp and no change to the task prerequisites or wash counter (R0192–R0200). Video samples from approximately **196.85–224.0 s** show nearly unchanged robot and object configurations (R0062–R0070).

The Planner explicitly recognized this stagnation. It re-localized the loose carrot and moved the empty gripper through two approach positions before resuming the same full-task skill (R0347–R0351; R0304–R0310).

The two `move_to` calls reached their commanded positions with reported final errors of approximately **3.5 mm and 8.8 mm** (R0206, R0213). That establishes successful positioning according to the tool, not carrot recovery; task predicates were unchanged immediately afterward (R0207, R0214).

The following skill call, step 17, did retrieve `vegetable1`: terminal grasp/contact flags were true, and the wrist image showed the long carrot held near the stream and tilted colander, alongside the already-contained second carrot (R0220–R0224). Video shows the approach to the loose carrot around **227.4–230.8 s**, followed by transport over the sink around **234.2–241.0 s** (R0071–R0075).

The restaging therefore preceded a productive recovery. It does not prove that restaging alone caused it, but the outcome was materially better than the preceding stationary calls.

### 5. Retrieval did not become successful placement; wash progress stalled

The next individual VLA execution, **step 18**, is the decisive failed recovery transition:

- `vegetable1` was detected during the call, but the endpoint showed no grasp/contact and an open gripper (R0227).
- `veggie1_in_colander` remained false.
- `washed_time` rose from 0 to 2, yet `vegetables_washed` remained false (R0228).
- The returned image clearly showed only the previously contained carrot in the colander; the retrieved carrot was no longer clearly located (R0230–R0232).

Video shows the gripper lowering beside the colander around **241.0–244.4 s**, then withdrawing or repositioning from **247.8 s** onward (R0075–R0080). These views support an unsuccessful placement outcome, but do not establish whether the carrot missed the opening, slid off the tilted vessel, bounced out, or was released elsewhere. Nor do they prove it was ever briefly contained.

Steps 19 and 20 produced no detected object grasp, no restored containment, and no further wash-counter increase (R0234–R0242). The Planner described the missing carrot as occluded in the sink area (R0355). That is plausible, but its exact final resting location remains unverified.

### 6. A second restaging did not restore progress

The Planner sampled visible sink-area geometry and commanded an approximately **18 cm upward retreat** of the empty gripper to improve the view (R0318–R0321; R0355–R0357). The move reached its target within approximately 8.6 mm, but did not change the substantive task state (R0248–R0249).

The final two full-task calls, steps 22–23, reported no detected grasp and left the wash counter at 2 (R0255–R0263). Video shows continuing arm motions near the faucet and sink through **322.45 s**, rather than renewed transport toward the stove (R0090–R0099, 291.9–322.45 s).

At the final recorded endpoint:

| Requirement | Recorded state |
|---|---|
| Both carrots in colander | No: vegetable1 false; vegetable2 true |
| Washing complete | No; counter remained 2 |
| Colander on counter beside stove | No: both predicates false |
| Overall task success | False |

These are endpoint grading results, supported by the sink-side final images—not merely the Planner’s conclusion (R0263–R0267). The Planner then saved a report and finished with status `stuck`; those operations added no physical verification (R0326–R0329).

## Explanations, competing evidence, and unresolved issues

### Manipulation progress was not consistently task progress

The skill initially manipulated individual carrots rather than preserving the loaded colander. This could reflect a learned individual-rinsing strategy, imperfect grounding of “in the colander,” or unintended displacement during manipulation. The unchanged full-task prompt rules out an explicit Planner instruction to remove the carrots, but does not reveal the VLA’s internal intent (R0108, R0115).

The first carrot’s early displacement created an additional recovery problem that persisted while the second carrot and colander were handled. Nevertheless, later successful grasps and sink transport are counterevidence to a blanket diagnosis of inability to manipulate the objects.

### Placement geometry is a plausible contributor, not an established cause

The colander was visibly tilted in the sink, and the recovered carrot approached near its rim and water stream (R0196, R0224). **If** the release pose was poorly aligned with that opening, the tilt could have contributed to failed containment. Slippage, collision, or release timing are competing explanations. Missing force and continuous wrist evidence prevents choosing among them.

### Visible water did not establish a completed rinse

Water was visible before the first manipulation, beside the separately held carrot, and over the sink-side colander (R0004; R0133; R0231). Thus, “the faucet was never turned on” is not a supported explanation.

**If** washing required both vegetables to satisfy a spatial condition, the missing carrot could explain the prolonged zero counter and later stall. Alternatively, stream alignment, exposure duration, or another undocumented grading condition could matter. The brief increase to 2 establishes limited registered progress, not two verified seconds of rinsing or successful washing of both carrots.

### Planner continuation, tool completion, and grading were distinct

The Planner repeatedly chose continuity when contact or object movement appeared productive, then restaged after repeated stagnation (R0335–R0358). This preserved some successful handling, but also allowed lengthy repetition while a key prerequisite remained false.

Across 20 skill calls, the tool consistently returned `ok: true` with `status: cap`, 40 chunks, and 320 applied action steps. Those returns indicate execution to a cap, **not completion of the task**. Likewise, no detected object grasp does not prove absence of all fixture contact.

The raw `vla_desync` flag became true after manual moves and false again after subsequent skill calls (R0307–R0311; R0321–R0323). Its meaning is not supplied; this pattern does not establish a synchronization fault as the cause of failure.

## Final synthesis

This was a **partial transport and recovery trajectory with persistent containment and rinse failure**. An early carrot displacement complicated the task; one carrot was successfully returned, and the colander reached the sink. A later recovery grasp retrieved the loose carrot but did not produce verified containment. Washing registered only limited progress, subsequent attempts stalled, and stove-side placement never began.

The narrowly supported lessons are to distinguish grasp activity from prerequisite recovery, verify both carrots’ containment after release, and reassess unchanged task relations rather than treating repeated capped calls as progress. The evidence does **not** justify a specific corrective grasp, release coordinate, or blind retrieval of the occluded carrot.