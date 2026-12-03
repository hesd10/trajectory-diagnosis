# N02 trajectory diagnosis

## Task and evidence limits

The task was to move **both ice cubes from the black bowl into the glass cup** (R0001). Initial images show two cubes in the bowl and a separate short glass; the taller vessel behind the glass is a different object (R0104–R0106, step 0).

The evidence comprises sampled video frames, step-boundary camera images, robot states, tool feedback, benchmark predicates, and historical Planner commentary. The video lasts 115.35 seconds, but **video seconds cannot be mapped exactly to tool steps** (R0002–R0003). Continuous wrist imagery, contact forces, and precise object trajectories are unavailable. Accordingly, visible outcomes can be identified more confidently than the exact release mechanics. Offline records are not assumed to have been Planner-visible, and Planner explanations are treated as claims rather than ground truth.

## Chronological process and findings

### 1. Inspection and initial localization

The Planner inspected step 0, described the bowl and glass as reachable, and sampled three pixel groups intended to localize the two cubes and glass (R0177–R0184; R0211–R0214). All back-projections returned valid coordinates.

These results establish that localization calls completed—not that the sampled points were verified object centers. The initial benchmark recorded neither cube in the cup and the gripper far from both (R0102).

### 2. First transfer: meaningful partial success

In the video, the gripper approaches and descends into the bowl around **1.2–6.05 seconds**, then moves toward the glass around **7.3–10.9 seconds**. One cube remains visibly in the bowl afterward (R0005–R0013). The arm continues making comparatively small movements near the glass through approximately 24 seconds (R0014–R0024).

At **step 1**, the first `rldx_arm` invocation reports a detected grasp of `ice_cube2`, but no continuing grasp at its endpoint. Crucially, the benchmark changes to `ice2_in_cup=true`, while `ice1_in_cup=false` (R0108–R0109). The close-up image also shows a cube inside the glass (R0112).

Thus, the first placement is supported by both imagery and benchmark feedback. The Planner correctly recognized partial completion and chose another full-task skill call (R0216). Its statement about preserving skill “history” describes its intended execution strategy; internal history handling is not independently demonstrated.

### 3. Second cube acquired, then left outside the glass

The video shows a second approach to the bowl around **25.5–29.15 seconds**, followed by withdrawal with the bowl appearing empty around **30.35–32.75 seconds** (R0025–R0031).

At **step 2**, tool feedback identifies `ice_cube1` as grasped, with `grasp_contact=true`, `held_apart=true`, and reported peak lift of 0.298. A close-up shows the cube between the fingers (R0115; R0119). The first cube remains graded inside the cup, while the held cube is outside it (R0116). This was successful acquisition, not yet successful placement.

The Planner continued the skill to place the second cube and withdraw (R0217). The video then shows movement around the glass, followed by withdrawal around **43.7–46.1 seconds**; a small cube is visible beside the glass once the arm clears the area (R0040–R0042).

At **step 3**, the gripper is open and no longer grasping `ice_cube1`; the benchmark still records that cube outside the cup (R0121–R0123). Step images clearly show one cube on the counter immediately beside the glass (R0126–R0127).

**This is the decisive failed placement:** the second cube was acquired but was not retained inside the destination. Its identity as `ice_cube1` follows from the grasp and task-state records, rather than visual appearance alone. The exact instant and mechanism of separation are not resolved.

### 4. Repeated skill calls did not reacquire the misplaced cube

The Planner recognized the cube beside the glass and continued the same full-task skill, then explicitly allowed one further call after observing no progress (R0218–R0219).

At **steps 4 and 5**, both calls report:

- no detected grasp and no endpoint grasp contact;
- an open gripper;
- unchanged task predicates: only `ice_cube2` inside the cup (R0129–R0130; R0136–R0137).

The video likewise shows prolonged withdrawal or small movements away from the objects, with the loose cube remaining beside the glass through approximately **47–80 seconds** (R0043–R0070). This is persistent non-reacquisition, not another observed transfer attempt.

The Planner’s “no contact” description is broadly consistent with the feedback, but the supplied grasp flags do not establish the absence of every possible incidental collision.

### 5. Explicit re-localization and three-waypoint recovery

After two unsuccessful calls, the Planner re-localized the loose cube and attempted a hover re-stage (R0220–R0224). The sampled median location was approximately **[3.274, −3.749, 0.925]** (R0195–R0196).

At **steps 6–8**, three `move_to` commands progressively brought the end effector toward that location, finishing near **[3.283, −3.751, 1.122]**. Reported endpoint errors were approximately 2.4, 10.1, and 10.2 mm (R0143, R0150, R0157). The final commanded hover was approximately 0.20 m above the sampled point.

These were successful **positioning operations**, not successful object recovery:

- the gripper remained open;
- both gripper-distance predicates remained “far”;
- neither cube’s containment state changed (R0144, R0151, R0158).

The step-7 close-up clearly shows one cube inside the glass and another beside it (R0154). In the video, the corresponding broad approach-and-withdrawal episode is visible around **81.3–86.15 seconds**, without assigning exact tool boundaries (R0071–R0075).

The Planner’s claim that the cube was near the reach limit is not independently established. Reaching a hover does not prove that a suitable grasp pose was reachable, but it also provides no evidence of a complete positioning failure.

### 6. Recovery abandoned without further task progress

The Planner handed control back to the full-task skill, then issued one more call after observing withdrawal without grasping (R0224–R0225).

At **steps 9 and 10**, both skill invocations again report no detected grasp, an open gripper, and unchanged containment predicates (R0164–R0165; R0171–R0172). The end effector moves away from the step-8 hover position rather than completing a pickup (R0156, R0163). Video frames show continued withdrawal and no visible cube recovery through **115.3 seconds** (R0075–R0099).

The Planner saved an audit and finished with status `stuck` (R0207–R0210). Those operations document its conclusion; they are not an independent physical verification. The final benchmark remains `success=false`, with only `ice_cube2` inside the cup (R0172–R0173).

## Explanations, competing evidence, and unresolved issues

### Failed placement versus failed initial grasp

The evidence favors a **placement or retention failure after acquisition**, rather than failure to pick up the second cube: step 2 shows a held cube and positive grasp feedback, whereas step 3 shows an open gripper and the cube beside the glass (R0115, R0119, R0122, R0127).

Conditionally, this could reflect an off-center release, loss during approach, or interaction with the cup rim followed by landing outside. The sampled views do not distinguish these mechanisms. The Planner’s “released beside the glass” accurately summarizes the observed endpoint but does not establish the precise release location or cause.

### Persistent withdrawal after the miss

Repeated open-gripper withdrawal could indicate that the skill failed to recognize or act on the remaining recovery state. The unchanged full-task prompt may also have been poorly suited to a cube now outside the bowl. These remain hypotheses: no internal VLA state or alternative-prompt comparison is supplied.

Re-staging changed the arm’s starting position but did not produce reacquisition. This argues against the original withdrawn arm position being the **sole** explanation, while leaving grasp orientation, visibility, reachability, and policy behavior unresolved (R0143–R0165).

### Localization and visibility

Valid back-projection does not establish semantic accuracy. Initial samples returned nearly identical heights around 0.925–0.927 m, so they do not independently verify distinct cube surfaces or the glass opening (R0180–R0184). Nevertheless, the first transfer and second acquisition succeeded, weakening any claim that initial localization error explains the entire failure.

The loose cube is clearly visible at step 7, but the final hover close-up does not clearly expose it (R0154, R0161). A visibility change could have affected recovery; the evidence does not establish that it did.

### Base motion and synchronization

Reported base drift becomes larger during later unsuccessful calls—0.054 and 0.027 at steps 4–5, and 0.056 at step 10—than during the second-cube placement call, which reports 0.006 (R0122, R0129, R0136, R0171). Later drift could have changed viewing or reach geometry, but it is not established as the cause of the original miss.

Offline `vla_desync` flags are true after manual moves and false after subsequent skill calls (R0198–R0204). Without defined semantics or internal state, these flags do not demonstrate a synchronization fault.

## Final synthesis

The run achieved **one successful placement, successful acquisition of the other cube, a failed second placement, and persistent failure to reacquire the misplaced cube**. Three explicit positioning moves succeeded geometrically but did not restore task progress.

All seven VLA calls returned `ok=true` while exhausting their 40-chunk limits with `status="cap"`; these are execution outcomes, not declarations of task success (R0108–R0171). The final `stuck` report appropriately distinguished them from the failed two-cube goal.

The narrowly supported follow-up priorities are the second-cube separation/landing interval and the skill’s withdrawal after re-staging. Avoid treating completed calls, reached hover coordinates, or historical grasp detection as evidence that placement or recovery succeeded. The supplied evidence does not justify a specific controller, grasp, or prompt fix.