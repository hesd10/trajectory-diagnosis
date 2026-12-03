# N17 trajectory diagnosis

## Task and evidence limits

The task was to move the fridge’s fruits onto the cutting board by the sink, while leaving non-fruit items in the fridge—not to cut the fruit or find a separate bowl (R0001).

The evidence comprises tool-step observations and feedback, historical Planner statements, and supplied frames from a 144.6-second recording. Video time and tool steps have **no established exact correspondence**; the video’s first frame is not guaranteed to be the reset state (R0002–R0003). Accordingly, the timelines below are compared without assigning exact video timestamps to calls.

The images support approximate object identities: an orange, leafy fruit on the lower occupied shelf; a yellow-green, pear-like fruit above it; a blue carton; and a round, spotted, cookie-like item (R0105–R0106). Their association with `fruit1`, `fruit2`, and the non-fruit labels is supported by subsequent tool feedback and images, but exact species and product identities are unnecessary and not established. Contact forces, continuous wrist imagery, and detailed object trajectories are unavailable.

## Chronological process and important findings

### 1. Initial inspection and localization: suitable starting access, destination ungrounded

At step 0, the fridge was already open and both shelves were accessible visually. Neither fruit was on the board; both non-fruit-in-fridge predicates were true (R0102, R0104–R0106).

The Planner recognized that the cutting board was outside the current view and delegated the transfer to the full-task skill (R0215–R0216). Two pixel batches were back-projected successfully, yielding upper and lower surface coordinates around heights 1.43 m and 1.09 m (R0179–R0182). These are valid geometric samples, not independent confirmation of semantic identity or graspability.

The Planner also read a historical policy document favoring continuation during productive interaction (R0183–R0184). This helps explain its later decisions; it is not evidence that continuation was actually productive.

### 2. Steps 1–2: repeated interaction with the lower fruit, but no secure terminal grasp

The first two full-task VLA calls reported:

- `grasp_detected: true`, with `grasp_obj: fruit1`;
- reported `peak_lift` values of 0.158 and 0.126;
- terminal `grasped: false` and `grasp_contact: false`;
- `status: cap`, after 40 chunks and 320 applied action steps each (R0108, R0115).

The returned wrist views still show the orange leafy fruit near the lower shelf’s front, alongside the cookie-like item (R0112–R0113, R0119–R0120). Thus, the calls produced manipulation activity, but not a verified retained grasp or transport.

The video independently shows repeated reaching, wrist rotation, and withdrawal around this shelf during roughly 0–30 seconds, without a visible departure carrying fruit toward the sink (R0004–R0024). The Planner continued the identical prompt because it interpreted the activity as ongoing fruit interaction (R0218–R0219). Both placement predicates remained false (R0109, R0116).

### 3. Step 3: the lower fruit disappears from its shelf, without confirmed transfer

The third call again reported a detected grasp of `fruit1`, but no terminal grasp or contact (R0122). In the returned shelf views, the orange leafy fruit is no longer visible where it had been; the cookie-like item remains below the pear-like fruit and carton (R0126–R0127).

This establishes **loss of the fruit from its previously observed shelf position**, not successful carrying. Its destination was unresolved at that endpoint. The Planner explicitly noticed the displacement but continued to “inspect where the transfer leads” (R0220). Neither board predicate became true (R0123).

The exact fall onset cannot be assigned from these observations. In particular, later floor visibility must not be treated as proof that the fruit fell during a specific earlier call.

### 4. Steps 4–5: interaction shifts to a non-fruit; the displaced fruit becomes visible on the floor

The next two calls changed their reported grasp identity to `non_fruit2`, with terminal `grasped` and `grasp_contact` still false (R0129, R0136). The step-4 wrist view centers the spotted cookie-like object close to the gripper, supporting an actual shift of manipulation toward that non-fruit rather than merely a Planner labeling error (R0133–R0134).

The Planner recognized this wrong-category interaction but retained the full instruction, reasoning that it preserved the requirement to leave non-fruits inside (R0221). Both non-fruit-in-fridge predicates remained true (R0130, R0137). This means the sampled location constraint was preserved; it does **not** mean the non-fruit was untouched.

At step 5, the orange leafy object is clearly visible on the floor immediately in front of the fridge, while the upper fruit and the two other items remain inside (R0139–R0141). This supports the Planner’s identification of the displaced object as `fruit1` (R0222).

In the video, the floor object becomes clearly exposed as the viewpoint retreats around 74.55–79.1 seconds (R0053–R0056). That is a **visibility time**, not necessarily the fall time. The preceding extended shelf-reaching sequence, approximately 30–70 seconds, does not show a clear successful transport (R0024–R0050).

Step 5 also has a substantial base displacement: reported drift increases to 0.365 m, compared with 0–0.004 m in the first four calls (R0108, R0115, R0122, R0129, R0136). The robot has moved away, but the evidence does not establish whether this was intended retreat, incidental motion, or another controller behavior.

### 5. Steps 6–7: recovery attempts fail to engage fruit; fridge access worsens

The Planner allowed another full-task attempt from the new stance, then one further retry after no progress (R0222–R0223). Both calls reported no detected grasp, no terminal grasp/contact, and unchanged placement predicates (R0143–R0144, R0150–R0151).

The floor fruit remained visible at step 6, while the upper fruit stayed inside (R0146–R0148). By step 7, the right fridge door had moved substantially inward, narrowing access to the shelves (R0153–R0155).

The video shows a prolonged low-progress interval around 79–102 seconds, followed by arm movement near the door around 103–111 seconds. The door swings inward while the hand is near its edge/handle region (R0056–R0077). By approximately 112.6 seconds, only a narrow opening remains (R0078).

This is important because “no contact” in the Planner’s narration is broader than the evidence supports: the feedback concerns grasp-related fields, while the images show possible fixture interaction. It does not establish absence of all physical contact.

### 6. Step 8: a bounded navigation correction succeeds geometrically, not functionally

After recognizing two no-grasp calls and obstructed shelves, the Planner re-localized the upper fruit and requested navigation toward its horizontal position with a 0.65 m tolerance (R0199–R0201, R0224–R0225).

Navigation returned `ok: true` and a final distance of approximately 0.643 m, satisfying that distance criterion (R0157). However, the returned images show the door nearly closed and the wrist/navigation views largely occupied by fridge surfaces (R0160–R0162). The correction therefore achieved the requested standoff without demonstrating a usable approach to the fruit.

There is also a bookkeeping uncertainty: navigation reports moving about 0.052 m from its own `start_pos`, whereas the displacement between the step-7 and step-8 recorded base positions is about 0.202 m (R0149, R0156–R0157). The supplied records do not explain the different starting positions, so the smaller number should not be treated as the entire between-observation movement.

The Planner performed another back-projection through the remaining opening and resumed the same full-task prompt (R0203–R0205, R0226–R0227). Valid depth samples again established a surface location, not collision-free reachability.

### 7. Steps 9–10 and termination: no recovery or placement

The last two VLA calls again exhausted their chunk caps without detecting a grasp or achieving either placement (R0164–R0165, R0171–R0172). Step 9 included approximately 0.18 m of base drift back away from the corrected stance (R0163–R0164). Final images show the robot outside the nearly closed fridge, without a visible payload (R0167–R0176).

The video likewise shows withdrawal around 120–123 seconds and little subsequent change through 144.55 seconds; the door remains narrowly ajar (R0083–R0099). No reopening or fruit recovery is demonstrated.

The Planner saved an audit and issued `finish(status="stuck")` (R0209–R0212, R0229). Those records document its conclusion, not a separate verification stage. The actual final task feedback is:

- both fruit-on-board predicates false;
- both non-fruit-in-fridge predicates true;
- `gripper_far` true;
- overall `success` false (R0172–R0173).

## Explanations, competing evidence, and unresolved issues

### Unstable acquisition is better supported than successful transfer

Repeated fruit-associated grasp detections, continued shelf-level motion, subsequent disappearance from the shelf, and later floor visibility support an unsuccessful acquisition/displacement sequence.

**If** the fruit was temporarily lifted, it may have slipped or been released prematurely. Alternatively, the gripper may have pushed or rolled it off the shelf without ever securing it. The terminal grasp flags and missing continuous close-up/contact evidence do not distinguish these mechanisms. Reported `peak_lift` values alone do not verify sustained carrying (R0108–R0122, R0140).

### Wrong-object interaction is supported; its semantic cause is not

The `non_fruit2` detections and cookie-centered wrist view support manipulation of a non-target item (R0129, R0133, R0136). **If** the controller treated it as a fruit, this could reflect semantic confusion. Alternatively, it may have encountered the neighboring object while searching after the fruit’s displacement. There is no explicit Planner command to remove a non-fruit, and the effective prompt remained correct.

### Door closure plausibly compounds failure, but does not explain its beginning

The narrowing opening is a credible later access obstacle. **If** the arm contacted the door, that contact could have driven its inward motion; passive hinge dynamics or other unobserved contact remain alternatives. The images do not establish intentional closure.

Crucially, fruit acquisition and placement had already failed while the fridge was widely open. Door obstruction is therefore a later deterioration, not an adequate explanation for the initial failures (R0112–R0127 versus R0153–R0162).

### Repetition preserved activity more reliably than progress

There were nine VLA invocations, all using the full task prompt and all ending at the cap. Each call’s `ok: true` indicates tool execution, not task achievement. None ended with a held object, and no sampled fruit-placement predicate became true (R0108–R0173).

Early continuation had some supporting evidence—fruit-associated detections and displacement—but no confirmed retained grasp. Later, the Planner recognized the floor fruit, wrong-object interaction, and obstruction yet obtained no effective recovery. The single stance correction changed distance without restoring access.

The unlocalized cutting board was another unresolved task prerequisite, but it cannot be identified as the immediate cause: the robot never demonstrated successful acquisition and transport far enough to test placement.

## Final synthesis and narrowly supported follow-up

This was a progression from **repeated unsuccessful lower-fruit acquisition**, through **fruit displacement and non-fruit interaction**, to **retreat, worsening door obstruction, and ineffective re-staging**. No fruit placement was achieved. The non-fruit location constraints remained satisfied at recorded endpoints, despite evidence of manipulation.

The record supports checking **retained payload and object identity before treating displacement as progress**, and checking **usable fridge access rather than distance alone after re-staging**. It also supports avoiding repeated identical retries once neither object engagement nor task predicates improve. It does not support a specific floor-retrieval maneuver, door-contact mechanism, or guaranteed repair.