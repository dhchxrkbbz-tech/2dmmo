"""Hero mocap clip specs: CMU take (cgspeed BVH conversion), source time range in seconds and processing.

loop: find the best-matching cycle inside `range` (period seconds), detrend root motion, close the seam;
speed: retime a loop to this ground speed (m/s); length: retime a one-shot to this many seconds;
root: loop (in place), pin (hips over the origin; the server moves the body), center, ref (hips at `ref_t`);
split: slice the built clip into named parts (seconds, cyclic flag);
warp: piecewise time map [(source s, clip s)]; window: bow-line IK weight (clip s: in0, in1, out0, out1), pitch
(aim degrees up), anchor_z / anchor_fwd / anchor_side (string anchor from the head bone);
heading: travel (default), face (mean hips facing), aim (left hand minus right hand at `aim_t`);
flight_s: jump flight retimed to this many seconds with the arc removed (EntState `jy` lifts the body);
ground: p20 (soles on the floor at the 20th percentile), start / end (standing first / last frames);
lead_in: (source second, seconds) blend from an earlier pose into the first frame;
track: planted ankle distance from the root line (m; hip-width tracking, knees forward-out);
damp: per-bone rotation scale (0..1) for noisy joints; ik: foot cleanup (default on). Licence and sources: docs/MOCAP_LICENSE.md."""
WALK_SPEED = 1.6  # hero walk; EntityAnim.MOCAP_WALK_SPEED mirrors it
RUN_SPEED = 5.0   # balance.player.move_speed_mps
SPRINT_SPEED = 8.0  # move_speed_mps x sprint_mult
HANDS = {"LeftHand": 0.6, "RightHand": 0.6}
TRACK = 0.10  # planted ankle distance from the root line (C-060: no cross-stepping)

CLIPS = {
    "idle": dict(take="82_08", range=(0.5, 8.0), loop=True, period=(2.5, 4.5), root="center", heading="face",
                 smooth=3.0, damp=dict(HANDS, Neck=0.3, Head=0.3)),
    "walk": dict(take="35_01", range=(0.3, 2.9), loop=True, period=(0.9, 1.3), speed=WALK_SPEED, phase=True,
                 track=TRACK, damp=HANDS),
    "run": dict(take="16_46", range=(0.05, 1.1), loop=True, period=(0.55, 0.85), speed=RUN_SPEED, phase=True,
                track=TRACK, damp=HANDS),
    "sprint": dict(take="143_01", range=(0.05, 0.8), loop=True, period=(0.45, 0.75), speed=SPRINT_SPEED, phase=True,
                   track=TRACK, damp=HANDS),
    "run_start": dict(take="143_03", range=(0.9, 1.75), track=TRACK, damp=HANDS, ground="start"),
    "run_stop": dict(take="143_02", range=(0.3, 1.1), track=TRACK, damp=HANDS),
    "jump": dict(take="13_39", range=(1.15, 2.2), flight_s=0.6, damp=HANDS, ground="start"),
    "roll": dict(take="127_23", range=(1.0, 2.1), length=0.65, lead_in=(0.45, 0.15), damp=HANDS, ground="end", ik=False),
    "dodge_left": dict(take="141_05", range=(0.45, 1.05), heading="face", length=0.45, damp=HANDS, ground="start"),
    "dodge_right": dict(take="141_05", range=(0.45, 1.05), heading="face", length=0.45, damp=HANDS, ground="start",
                        mirror=True),
    "leap": dict(take="49_04", range=(1.2, 2.1), length=0.6, damp=HANDS, ground="end"),
    # Ranger shots (WPN-002) from the same take: nock at the bow, draw to the jaw, release on the gameplay moment
    # (EntityAnim.IMPACT_S: attack_bow 0.567 s, piercing_shot 0.4 s, arrow_rain 0.6 s), follow-through.
    "attack_bow": dict(take="79_86", range=(2.35, 4.6), heading="aim", aim_t=3.6, root="ref", ref_t=3.6, ground="start",
                       warp=[(2.35, 0.0), (3.4, 0.4), (3.77, 0.567), (4.6, 0.867)], window=(0.08, 0.36, 0.6, 0.82), pitch=12),
    "piercing_shot": dict(take="79_86", range=(2.35, 4.6), heading="aim", aim_t=3.6, root="ref", ref_t=3.6,
                          ground="start", warp=[(2.35, 0.0), (3.35, 0.3), (3.77, 0.4), (4.6, 0.8)],
                          window=(0.06, 0.27, 0.43, 0.7), pitch=12),
    "arrow_rain": dict(take="79_86", range=(2.35, 4.6), heading="aim", aim_t=3.6, root="ref", ref_t=3.6, ground="start",
                       warp=[(2.35, 0.0), (3.4, 0.42), (3.77, 0.6), (4.6, 1.1)], window=(0.08, 0.38, 0.64, 0.95),
                       pitch=55),
    # One take sliced into draw (raise + draw), hold (loop at full draw) and release (follow-through, lower).
    "bow": dict(take="79_86", range=(2.35, 4.9), heading="aim", aim_t=3.6, root="ref", ref_t=3.6, ground="start",
                split={"bow_draw": (0.0, 1.1, False), "bow_hold": (1.1, 1.4, True), "bow_release": (1.4, 2.55, False)}),
}
