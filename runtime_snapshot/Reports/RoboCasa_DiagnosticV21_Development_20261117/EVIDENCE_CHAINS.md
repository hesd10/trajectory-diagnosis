# 取证与事件更新定位（原文摘录）
各条只是可追溯的原记录，不新增因果裁决。

## Q68
来源：p1\runs\robocasa-diagnosticv21-development-20261117\generation\Q68\attempt_02
```json
{
  "id": "Q001",
  "stage_created": "L1",
  "question": "What is visually established during the early reach-and-withdraw episode: ladle displacement, clearance from drawer support, or transport with the gripper?",
  "gap": "The supplied 19.95–32.2 s frames place the drawer mostly behind the arm/right edge. Step 2 reports grasp_detected=true but grasped=false; a physical pickup must not be inferred from that summary.",
  "priority": 1,
  "alternatives": [
    "The ladle is moved or briefly lifted and returns to the drawer.",
    "The arm moves without visually established ladle transport; detection alone does not establish pickup."
  ],
  "evidence_refs": [
    "E-31d56548eaaac24416314bf2544d7a8b35d4d7c8b44677095b445f2cb6674a4f",
    "E-9a86a93e60addd974139ad2ad0ddcfb34ede22253dd63a910e2f0fe096ede98c",
    "E-2ac05cdf45b3407fe2a69c803e721e8656180f3f8741dfe80f99a72b76e5f120",
    "E-7ee7d38be9a30043ad11de01fab94bdde771c5f365f4376c26313cc71e60fe20",
    "E-e079185b60805d4be9668955c8376cd029a7e31b1628c49be6bbc05c951fadc9",
    "E-9d1a53553d865873442f0bcda776731cf1c6e13171c18e67ed6e349689e92bb0",
    "E-f1d9f243611be95757f54c3d3bdc3d5201ff361c911549a8ebdfc656a685e426",
    "E-b04cb573fe7ed0507ad7fd20ab5467d7f1b67f5473d4ee944d63430449286b51",
    "E-64ac704741375d4c90b4de3e396599c385ab579fdce70227908c1c3693ba88c2",
    "E-d9dbffb42593ab635939a2a568c0cd28686353849a2f7b79e00dfe6e286a8d13",
    "E-27e9f8e7743b4192a34a0c7ce71912df49a3b4927dc40afafd207f85f4b74683",
    "E-42817c961310a088929aebc35e91f5800498604f9bf3bf022819bfb5e4b2f61c",
    "E-58f26b2c3562351c9a2119d304274613cd81befca6762723504046620e492cd9",
    "E-a9f043660efa338076e80183acaf89965e2b039b9ed22aa4129ee83b2606a54c",
    "E-7d6cad10314b4c04065736e0da5c8401a1f4d3c56e6a10797a9c2cd3ff7923ac",
    "E-009130955849b66b235f7a9b024976a3bb9ea5e3712ac9348fc4230964ad7357",
    "E-646d59d8997d79a58c4d9c6ff6ca9c56e05052da7f232229d32d9144d7643375",
    "E-21ccc8446af2d40314fe1dd4c4dab850bd97c9eb94266173035ef73c0caaf1f9",
    "E-b6d5602bee18142dbb5292f893ea06af92dcd96aea3a1ff402729f84998fc778",
    "E-5f27ee5334ed1cd56a415d8bb799cf7ca2dabab8cb9c569a5af8998d98bffa07",
    "E-a612425b0f9c5b63df6f1d15704194c83e355c47a1c71a10a25fa24b4a1373ca",
    "E-0e9e2cffde160116268db95b6b2016c403da7fe0bcb6cd81b5fb4127ffe5adee",
    "E-061dbda36e6a087ae0b6214ac864920e81bb0b7a127f9f8d94428a34f84aea56",
    "E-f9fe4ad030553c8042263223cebfd08db2a7f44177ef2fae6fba4798f8c51a63",
    "E-a5f039b1e1a409fe8b236e83e5469b694aa54c2348776a80189bafd607c3ec08",
    "E-f19f2a888ecd4bbe4315e1bbcb7615e94a3728675668245e2fff522c5460f3aa",
    "E-924e374506456c48d64ae6b97026fa34fbf8f315da49b89ab9b6558ee0785999",
    "E-54e2259614d319711c68ce8b467de932e785992a46c20355796ea8f18db2f39b",
    "E-48de668a11b2e1eb0ac8b7a9a205de3b430bcd6c038fdee9cd984bacada4f003",
    "E-636d5652ba705c9d9b5072cf7e9aee62c8ff584d358c36bd52d77b9e53a17244"
  ],
  "tools": [
    {
      "operation": "video_frames",
      "request_id": "823ed3affa83edf0b46215d5"
    },
    {
      "operation": "video_frames",
      "request_id": "b5795b5274a59bf85e806004"
    }
  ],
  "observed_video_windows": [
    [
      21,
      31
    ],
    [
      21,
      31
    ]
  ],
  "belief_before": "Transient detection could indicate pickup, but the target is obscured.",
  "belief_after": "Rendered 21–31 s neighbors establish a descent, low dwell, rise and renewed wrist rotation, but no trackable ladle transport. Existing step 7–8 wrist images establish the ladle is again/still inside the open drawer.",
  "status": "unknown",
  "unresolved_reason": "The target is behind the arm/right image boundary during the early interaction; no continuous alternative view is available. Rerendering repaired an initial text-only image response, not a new physical observation."
}
```
L4显式修订：
```json
[
  {
    "event_id": "E06",
    "action": "revise",
    "reason": "Incorporate the useful Q004 crop returned during L3 into the final process account. It adds dense local approach/front-overlap detail while still occluding the force-producing interface. Preserve observed retraction/closure; do not promote it to a proven robot push or demote it because force attribution is unknown.",
    "evidence_refs": [
      "E-6040dbf68927298534bd20d67d5c0aa2a6fe28f37a9e40a8804f96f5af95bb4a",
      "E-c649ee1dc73186f51f346daa5aef23567ebfc526d5c5d81099cd3d73d4d5e08b",
      "E-8f929f1faa3c7598d30352fe718f2869537cf09441b123b41a24c29bf8a68741",
      "E-fe4a3ca2eb4977c02c7785cf93bb41153107d1652e239123c7630b4d729dd1e2",
      "E-800f3554eb4286c6aa647af5e84b3093c8af4ef45ca8ae747bf899ad557bc857"
    ]
  },
  {
    "event_id": "E07",
    "action": "revise",
    "reason": "Replace L2's categorical uncertainty-field wording 'not a ladle-carrying excursion' with the narrower supported conclusion that robot/camera travel is observed and ladle transport is not visually established. Keep the departure, route reversal, sink-side endpoint and returned no-grasp fields unchanged; no carrying event is added.",
    "evidence_refs": [
      "R0053",
      "R0054",
      "R0055",
      "R0056",
      "R0057",
      "R0058",
      "R0164",
      "R0167",
      "R0168",
      "R0169"
    ]
  }
]
```

## Q62
来源：p1\runs\robocasa-diagnosticv21-development-20261117\generation\Q62\attempt_01
```json
{
  "id": "Q001",
  "stage_created": "L1",
  "question": "During the close approach and subsequent reversals at video 44–60 s, does the drawer move with the gripper, or does the gripper withdraw independently?",
  "gap": "Existing neighboring video frames and step-3 wrist/nav views establish proximity but not engagement or transient drawer displacement during reversals.",
  "priority": 1,
  "alternatives": [
    "Gripper approaches and withdraws without visible drawer translation",
    "Brief drawer motion occurs during engagement",
    "Occlusion prevents contact assessment"
  ],
  "evidence_refs": [
    "E-8ee08c37e8f2b34b634ac2348dbfad81fc42e2e67e67d08baf761d6d0f804a77",
    "E-f924b684800f453e9b338c166489ebf699403a0628db2d3f3f41fc15410b48c6",
    "E-69cc52b7516ea4db29a21c238b2ef13d897c8be08c379470a7cb18137bc1f1da",
    "E-c4f0d9e599a9b398b552af0a1b2ac27d49346873929e3f8852a817a61a01a94d",
    "E-170b163fa8d22104bfe8c5e47b2081865f580becd42b4ba2e203ac117cad8969",
    "E-b9276a7ad2314435265234f8a03e79eb52caa70e56b1c6b403f0dffe7a10335c",
    "E-e324a7c51b13e17037c13540e7a8c7702b746963796cdeb8d6b369c60f771ff2",
    "E-a5aba662c8419c47101c4812e97a1af74dcafa31761d461833b441c22babbd86",
    "E-c1565fd2738f4ca303f61b1bef57b471e8078cae7db9b4ae46b301dae95b9ae3",
    "E-1a0d4e87b352108ad6ad043cd3041871f4a3de971d3e991148b469921a8f7a2f",
    "E-e1d7ccc19fbb40bfdf5cc01713d1a104d8a9bb62bfeed56035c421691e23ffe8",
    "E-76fda19f6c77dba03509a0c4474754e024f24d536c5c45309f373537e9ab9557",
    "E-bce44bb1b19b0bad506dca333637a118b19da3305ee4181d2968ecb22534c4bb",
    "E-fd8f604de17ccb9090b74d9634727d822ab7e307f200c019c3058331af1ac759",
    "E-1d0f6db4b8d87c8e1858d6acad008d587ef72a13db8c3853201f1e8c5ad3f1e9",
    "E-1737d8f7e9bb4b40e1b499d516fc823e39f5173f8e468b4d558ce11ce8601650",
    "E-2e43107f37166401c6faeca82a5d4801ae593d600041b411fe7cb6d619f0dc77",
    "E-a7c5f6a0c95bd9fdd3a12943ed50ad6300172d1cb20b391a60895887ebe6af96",
    "E-57e3d28ca3c2208df9c4397f26582b42388c1c6ace7988d610ff8af3f0a33455",
    "E-f123ea8a5a28fe9f952cd02338d95a194b30c891af87e213ebfe3dc898ce0abe",
    "E-a32c209dbcfcd368edc7847515e24d46b07492c76dad3bdf65dcf295a62dd286",
    "E-71bc50d7172b59055fae94a841522fe947ff40e33398e85b61954437d73ac38e",
    "E-78f7c8f8c653299d1d047b7808dd3204701ca542e270fd62178c4515345b881d"
  ],
  "tools": [
    {
      "operation": "video_frames",
      "request_id": "6b12d547ff7f445b4e5ecb47"
    },
    {
      "operation": "video_frames",
      "request_id": "b0f3b699f12bdb563c7486c3"
    }
  ],
  "observed_video_windows": [
    [
      48,
      59
    ],
    [
      48,
      59
    ]
  ],
  "belief_before": "Near-handle appearance could conceal engagement or transient opening.",
  "belief_after": "Half-second crops show a near-front pose through about 52 s, downward withdrawal, renewed rise near 56.5–57.5 s, and another retreat by 59 s. No discernible drawer translation accompanies these motions. A grasp or brief physical touch remains unestablished.",
  "status": "unknown",
  "unresolved_reason": "Small image scale and gripper occlusion do not resolve finger/handle contact or subpixel joint movement; absence of visible translation is not a force measurement."
}
```
L4显式修订：
```json
[
  {
    "event_id": "E17",
    "action": "revise",
    "reason": "The original half-second images support withdrawal, renewed approach and another retreat, but do not measure handle possession. Replace 'not continuous retention of the handle' with the explicit evidential statement that continuous possession and an earlier secured grasp are not established. This resolves any definite possession reading without weakening the observed motion, seated drawer or failed endpoint.",
    "evidence_refs": [
      "E-c1565fd2738f4ca303f61b1bef57b471e8078cae7db9b4ae46b301dae95b9ae3",
      "E-bce44bb1b19b0bad506dca333637a118b19da3305ee4181d2968ecb22534c4bb",
      "E-a7c5f6a0c95bd9fdd3a12943ed50ad6300172d1cb20b391a60895887ebe6af96",
      "E-78f7c8f8c653299d1d047b7808dd3204701ca542e270fd62178c4515345b881d",
      "R0125",
      "R0126",
      "R0127"
    ]
  }
]
```

## Q80
来源：p1\runs\robocasa-diagnosticv21-development-20261117\generation\Q80\attempt_01
```json
{
  "id": "Q001",
  "stage_created": "L1",
  "question": "What ordered withdrawals, direction reversals and renewed approaches occur around the kettle handle during video 53–69 seconds, and does the kettle itself move or leave its support?",
  "gap": "Existing neighbors show repeated excursions but leave their intermediate clearance and return ordering sparse; step views do not provide a synchronized continuous view.",
  "priority": 1,
  "alternatives": [
    "The hand withdraws and returns while the kettle stays supported.",
    "The kettle moves with the hand.",
    "Apparent changes mainly reflect viewpoint or occlusion."
  ],
  "evidence_refs": [
    "E-28d0c36200fd07799dbc32049b566585de5aaaf914150b2277bd2fd2824a559f",
    "E-66e99fb17d341bfc2cf6ecdcd398fa588d9efcc46c5095beeefddd3cc2ac0801",
    "E-cd2246ca7c8f92bfedb9d3bb139ceb8e72a9ed7a1f7568ca1074d8613303307f",
    "E-3176f1818a3eb61d49f84f4c983be1df2031005ee9a4ccbe887eeefb14d0426f",
    "E-85e8d883eab80afd928973ff25c7300c82276d1b232ef7f852c69e7a3605c4da",
    "E-88d5bddcbbd2433e6d3c14c5a0e88e9622c394f49b04a181a1bb04913b7879b8",
    "E-3c5136cc6b43a0c7bd6b0ecc34f6c41f3c43e28eb58d8efb9d4120a1805dcbd7",
    "E-5544e916c9836781bb001faec275898f2b25b5a621f3a424fb482e56d58393ef",
    "E-af763c6a38f597633474cd9a385761b858c5ae43fdf0ba92bca654630fdedbbf",
    "E-4799a037b007627e19abb67385dbb35454c89075f9345f021f2a4e847994dfbf",
    "E-90629e56f5ca684acef8e0fa50da1acc0d891a20bf8aedafd3bf40355682956c",
    "E-563b720d00e72e29fe900e1d8f189623de7347f62ef4ccab80d3b4939bc97a0d",
    "E-e18191dbb81592a28eb7836886fc67703afbb635a5d2221a8369b8448f686184",
    "E-4cf81d24a511fbbc71d94d4e820ceb30b309065e220c7208da9e2d5e10cad701",
    "E-cab213f8f404fdfde0729c21466e11dc7c39176f4f33b7ab5b1fd0b89eb4d140",
    "E-53729d4d8c69d0b0380beb628b6d54600de200e6aa7e737daf58208bdf0feff5",
    "E-b39665d9d0e6ad136ecbf20294f33acc1e442b4395cb82232fd16690606f9541",
    "E-dd6f8e1c7b91f2dd05df2f9d8cc8cdb9ff7772b3547a19895d8672b35b737d25",
    "E-a72cb37fd6c79aefadb35980d28973cf2cd927816a116dd271a045e73dfda52a",
    "E-727994ccc7d691ede606eaadefc0575b60ea6ac6d2af9f8025604c969494e09c",
    "E-4802fbc396c0fbb2886417c35ee9e2900247b6e4b837f46de41bf85c366b5de5",
    "E-cdcf720cfd460a68f48f556c1b26a41003e778056f875636d82fb69da6cc3c89",
    "E-c3e1680dced7a07d5d4fea1d279aac3cb1b7a9a2fa238e1ad6044ff0e7b67caf",
    "E-dc05b4c653d17eb0a0949cadccdc4f9d67ff585ed831483ccec4190d7ac9c6a1",
    "E-3cc13e539e1dd9284b03fa6ac8c22b2999f2121a7f67dc07dc570b26d2289b63",
    "E-a4051f9e8a26910155e74e15c4aaae5fc09f1ee9941ef3dbf25dc5b824947f3e",
    "E-9fb05ca3f8d4882874359fc409c312433e35e14d7d78aa12e0d515d1a95687d1",
    "E-9f84202dc03838350b973b61a17c9b64a3778202fe2780c0d55e549b0c82838b",
    "E-da405a9fe2c5b80b4a8cf8f54d064c40c9e5ae955ca92bbb69323f98ab63e3e0",
    "E-743e2c9bb0bf9511d598f0de73c934c1444a7c33de6eba75bb6d90a86f330918",
    "E-c7cbc62dac4ce0cf0d977a777ec01872a24d0375da4776a669e110488136cc6b",
    "E-c721ac1be66f20540b09e98bd82fdd74e754175dc6bca2267ab3e7c3b4c2cb87"
  ],
  "tools": [
    {
      "operation": "video_frames",
      "request_id": "330209976d19dfc8a9740e29"
    },
    {
      "operation": "video_frames",
      "request_id": "04c9f252ffc2c1a8121cf220"
    }
  ],
  "observed_video_windows": [
    [
      53,
      69
    ],
    [
      53,
      69
    ]
  ],
  "belief_before": "Coarse frames suggested several withdrawals and returns but their intermediate ordering was sparse.",
  "belief_after": "Approximately half-second samples distinguish three ordered outward-and-return excursions: 53–58.15 s, 58.65–62.8 s, and 63.3–69 s. The gripper changes pose and proximity while the kettle remains visibly upright on the counter, with no discernible carried motion.",
  "status": "resolved",
  "unresolved_reason": "Exact contact and lever displacement remain unresolved; these are not required to establish the visible excursions and supported kettle endpoints."
}
```
L4显式修订：
```json
[
  {
    "event_id": "E21",
    "action": "revise",
    "reason": "Incorporate the useful L3 Q004 observation into the final process account: the 108.5–110.4 s crop confirms local final hand rotation/lowering beside the upright kettle but does not resolve lever movement or contact. Preserve the supported endpoint and motion; add no press event and no causal conclusion.",
    "evidence_refs": [
      "R0097",
      "R0098",
      "R0099",
      "E-576586e9bcf739cf52f141fbc4273d69445989323985efb4b4e3c1c54585f629",
      "E-9bb2f386422c72b6d5074f69e2cd1bc9b21cb14cc45beb240ec317e3feda9a5d",
      "E-d5117623a22143c035f9e4d8191b684419f1cf7e4e434d2209a210a1d1a0e6af",
      "E-4713b3ac07db2715f6ac7ad597a217f1f85853f487dcbb1a2ea1ce3ff61a9bbd"
    ]
  }
]
```
