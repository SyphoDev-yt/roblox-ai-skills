"""R6 pose library for the cutscene engine.

A pose is a table of six joints, each {x, y, z} degrees in the PARENT part's axes:
    Root  torso vs root part   x + leans BACK, y + turns LEFT, z + leans LEFT
    Neck  head vs torso        x + looks UP,   y + turns LEFT, z + tilts LEFT
    RS/LS shoulders, RH/LH hips: x + swings the limb FORWARD, y twists it, z + raises it OUT to its
          own side (the engine mirrors y/z for left limbs, so one table reads the same both sides)

Body mechanics that were got wrong once and fixed (keep them):
  - a RIGHT punch twists the torso LEFT (Root y > 0) so the right shoulder drives forward, and the
    neck turns back the other way to keep the eyes on the target; a left jab is the mirror
  - an orthodox guard (left lead) turns the torso RIGHT (Root y < 0)
  - R6 limbs are rigid blocks: no elbows or knees. Kneeling = lower the root ~0.55 and swing one
    leg forward 80, the other back -72; deeper drops sink limbs into the floor
  - flight: pitch the whole body with the actor key's `pitch` (-70 = superman), then lift the
    head with Neck x so the eyes still look where the body travels

Numbers started from roblox-animation's pose-recipes and were judged on edit-mode frames.
"""
from __future__ import annotations

NEUTRAL = {"Root": [0, 0, 0], "Neck": [0, 0, 0], "RS": [0, 0, 4], "LS": [0, 0, 4], "RH": [0, 0, 2], "LH": [0, 0, 2]}

POSES = {
    # --- standing / attitude
    "idle_cool": {"Root": [2, 0, 0], "Neck": [6, 0, 0], "RS": [-8, 0, 3], "LS": [-8, 0, 3]},
    "idle_ready": {"Root": [-6, 0, 0], "Neck": [4, 0, 0], "RS": [20, 0, 12], "LS": [20, 0, 12], "RH": [4, 0, 6], "LH": [-2, 0, 6]},
    "stance": {"Root": [-8, -30, 0], "Neck": [0, 26, 0], "RS": [55, 0, 18], "LS": [75, 0, 8], "RH": [-18, 0, 8], "LH": [22, 0, 8]},
    "stand_hunched": {"Root": [-14, 0, 0], "Neck": [14, 0, 0], "RS": [10, 0, 12], "LS": [10, 0, 12], "RH": [6, 0, 8], "LH": [-6, 0, 8]},
    "arms_crossed": {"Root": [3, 0, 0], "Neck": [5, 0, 0], "RS": [70, 0, -35], "LS": [62, 0, -38]},
    "point": {"Root": [-4, 15, 0], "Neck": [0, -12, 0], "RS": [90, 0, 6], "LS": [0, 0, 6]},
    "offer_hand": {"Root": [-12, 0, 0], "Neck": [-25, 0, 0], "RS": [60, 0, 4], "LS": [2, 0, 6], "RH": [4, 0, 6], "LH": [-4, 0, 6]},
    "stand_hand": {"Root": [-6, 0, 0], "Neck": [-6, 0, 0], "RS": [55, 0, 4], "LS": [2, 0, 5], "RH": [0, 0, 4], "LH": [0, 0, 4]},
    "laugh": {"Root": [22, 0, 0], "Neck": [30, 0, 0], "RS": [-10, 0, 60], "LS": [-10, 0, 60], "RH": [0, 0, 16], "LH": [0, 0, 16]},
    "taunt": {"Root": [6, 0, 0], "Neck": [10, 0, 8], "RS": [100, 0, 20], "LS": [-10, 0, 10]},
    # --- ground movement
    "walkA": {"Root": [-3, 0, 0], "Neck": [4, 0, 0], "RS": [-18, 0, 4], "LS": [18, 0, 4], "RH": [22, 0, 2], "LH": [-22, 0, 2]},
    "walkB": {"Root": [-3, 0, 0], "Neck": [4, 0, 0], "RS": [18, 0, 4], "LS": [-18, 0, 4], "RH": [-22, 0, 2], "LH": [22, 0, 2]},
    "dashA": {"Root": [-38, 0, 0], "Neck": [30, 0, 0], "RS": [-75, 0, 12], "LS": [-75, 0, 12], "RH": [42, 0, 4], "LH": [-36, 0, 4]},
    "dashB": {"Root": [-38, 0, 0], "Neck": [30, 0, 0], "RS": [-75, 0, 12], "LS": [-75, 0, 12], "RH": [-36, 0, 4], "LH": [42, 0, 4]},
    "jump_tuck": {"Root": [-15, 0, 0], "Neck": [10, 0, 0], "RS": [40, 0, 35], "LS": [40, 0, 35], "RH": [62, 0, 8], "LH": [40, 0, 8]},
    "land_crouch": {"Root": [-28, 0, 0], "Neck": [24, 0, 0], "RS": [-35, 0, 38], "LS": [62, 0, 14], "RH": [66, 0, 12], "LH": [-70, 0, 8]},
    # --- strikes and defence
    "punch_wind": {"Root": [-6, -35, 0], "Neck": [0, 30, 0], "RS": [-25, 0, 30], "LS": [70, 0, 6], "RH": [-25, 0, 10], "LH": [25, 0, 8]},
    "punch_hit": {"Root": [-18, 30, 0], "Neck": [0, -28, 0], "RS": [95, 0, -6], "LS": [-20, 0, 25], "RH": [-30, 0, 8], "LH": [30, 0, 6]},
    "punch_hit_L": {"Root": [-15, -28, 0], "Neck": [0, 25, 0], "LS": [95, 0, -6], "RS": [30, 0, 20], "RH": [25, 0, 8], "LH": [-28, 0, 6]},
    "block_x": {"Root": [-6, 0, 0], "Neck": [-10, 0, 0], "RS": [82, 0, -30], "LS": [82, 0, -30], "RH": [-12, 0, 8], "LH": [16, 0, 8]},
    "catch_fist": {"Root": [-6, -15, 0], "Neck": [0, 12, 0], "LS": [90, 0, -8], "RS": [-10, 0, 8], "RH": [-10, 0, 8], "LH": [12, 0, 8]},
    "dodge_lean": {"Root": [22, -25, 0], "Neck": [-14, 25, 0], "RS": [10, 0, 15], "LS": [10, 0, 15], "RH": [18, 0, 8], "LH": [-14, 0, 8]},
    "kick_chamber": {"Root": [12, 0, 0], "Neck": [-8, 0, 0], "RH": [82, 0, 6], "LH": [0, 0, 4], "RS": [35, 0, 40], "LS": [20, 0, 45]},
    "kick_front": {"Root": [22, 0, 0], "Neck": [-16, 0, 0], "RH": [112, 0, 0], "LH": [-5, 0, 4], "RS": [-10, 0, 55], "LS": [-10, 0, 55]},
    "roundhouse": {"Root": [18, 40, 22], "Neck": [0, -35, -15], "RH": [95, 0, 55], "LH": [0, 0, 10], "RS": [30, 0, 70], "LS": [0, 0, 60]},
    "knee_strike": {"Root": [-10, 0, 0], "Neck": [10, 0, 0], "RH": [100, 0, 0], "LH": [-10, 0, 4], "RS": [45, 0, 30], "LS": [45, 0, 30]},
    "hammer_up": {"Root": [10, 0, 0], "Neck": [15, 0, 0], "RS": [170, 0, -12], "LS": [170, 0, -12], "RH": [10, 0, 6], "LH": [-10, 0, 6]},
    "hammer_down": {"Root": [-35, 0, 0], "Neck": [25, 0, 0], "RS": [60, 0, -12], "LS": [60, 0, -12], "RH": [25, 0, 6], "LH": [-20, 0, 6]},
    "elbow": {"Root": [-12, 35, 0], "Neck": [0, -30, 0], "RS": [80, 0, -60], "LS": [20, 0, 25], "RH": [-15, 0, 8], "LH": [20, 0, 8]},
    # --- reactions
    "hit_gut": {"Root": [-40, 0, 0], "Neck": [-10, 0, 0], "RS": [35, 0, 25], "LS": [35, 0, 25], "RH": [15, 0, 8], "LH": [-15, 0, 8]},
    "hit_head": {"Root": [16, -20, 0], "Neck": [8, -40, 22], "RS": [30, 0, 55], "LS": [20, 0, 45], "RH": [20, 0, 10], "LH": [-12, 0, 10]},
    "fly_back": {"Root": [25, 0, 0], "Neck": [-30, 0, 0], "RS": [80, 0, 55], "LS": [80, 0, 55], "RH": [45, 0, 15], "LH": [35, 0, 15]},
    "hurt_curl": {"Root": [-45, 0, 0], "Neck": [-20, 0, 0], "RS": [40, 0, 20], "LS": [40, 0, 20], "RH": [55, 0, 10], "LH": [40, 0, 10]},
    "slump": {"Root": [18, 0, 8], "Neck": [-28, 8, 0], "RS": [-8, 0, 30], "LS": [-4, 0, 26], "RH": [88, 0, 14], "LH": [84, 0, 8]},
    "lie_back": {"Root": [0, 0, 0], "Neck": [-10, 20, 0], "RS": [10, 0, 60], "LS": [0, 0, 40], "RH": [0, 0, 12], "LH": [8, 0, 6]},
    "rise_knee": {"Root": [-20, 0, 0], "Neck": [18, 0, 0], "RS": [30, 0, 25], "LS": [55, 0, 10], "RH": [80, 0, 8], "LH": [-70, 0, 8]},
    "kneel": {"Root": [-25, 0, 0], "Neck": [-15, 0, 0], "LS": [30, 0, 20], "RS": [55, 0, 6], "RH": [80, 0, 8], "LH": [-72, 0, 8]},
    "kneel_lookup": {"Root": [-18, 0, 0], "Neck": [28, 0, 0], "LS": [30, 0, 20], "RS": [55, 0, 6], "RH": [80, 0, 8], "LH": [-72, 0, 8]},
    "kneel_reach": {"Root": [-14, 0, 0], "Neck": [24, 0, 0], "LS": [30, 0, 20], "RS": [70, 0, 4], "RH": [80, 0, 8], "LH": [-72, 0, 8]},
    # --- power
    "power_crouch": {"Root": [-18, 0, 0], "Neck": [12, 0, 0], "RS": [30, 0, 24], "LS": [30, 0, 24], "RH": [14, 0, 16], "LH": [-10, 0, 16]},
    "power_scream": {"Root": [16, 0, 0], "Neck": [32, 0, 0], "RS": [-15, 0, 32], "LS": [-15, 0, 32], "RH": [0, 0, 14], "LH": [0, 0, 14]},
    "roar": {"Root": [18, 0, 0], "Neck": [26, 0, 0], "RS": [-10, 0, 45], "LS": [-10, 0, 45], "RH": [-4, 0, 16], "LH": [-4, 0, 16]},
    "orb_form": {"Root": [-10, 18, 0], "Neck": [-14, -15, 0], "RS": [65, 0, 4], "LS": [70, 0, -35], "RH": [-10, 0, 10], "LH": [15, 0, 8]},
    "charge_hand_low": {"Root": [-12, 25, 0], "Neck": [0, -22, 0], "LS": [-25, 0, 25], "RS": [10, 0, -30], "RH": [22, 0, 8], "LH": [-18, 0, 8]},
    # beam attacks: charge with both hands at one side, fire with both arms thrust forward
    "beam_charge_side": {"Root": [-6, 38, 0], "Neck": [0, -34, 0], "RS": [-35, 0, 22], "LS": [-10, 0, -40], "RH": [-20, 0, 10], "LH": [24, 0, 8]},
    "beam_fire": {"Root": [-12, -4, 0], "Neck": [2, 4, 0], "RS": [92, 0, -9], "LS": [92, 0, -9], "RH": [-22, 0, 9], "LH": [22, 0, 9]},
    "beam_charge_wide": {"Root": [0, -45, 0], "Neck": [0, 42, 0], "RS": [85, 0, 55], "LS": [85, 0, -48], "RH": [-14, 0, 10], "LH": [18, 0, 10]},
    "beam_fire_wide": {"Root": [-14, 6, 0], "Neck": [2, -6, 0], "RS": [92, 0, -9], "LS": [92, 0, -9], "RH": [-22, 0, 9], "LH": [22, 0, 9]},
    "ki_blast_R": {"Root": [-8, 25, 0], "Neck": [0, -22, 0], "RS": [92, 0, 0], "LS": [-10, 0, 15], "RH": [-14, 0, 8], "LH": [16, 0, 8]},
    "ki_blast_L": {"Root": [-8, -25, 0], "Neck": [0, 22, 0], "LS": [92, 0, 0], "RS": [-10, 0, 15], "RH": [16, 0, 8], "LH": [-14, 0, 8]},
    "clashR": {"Root": [-30, 15, 0], "Neck": [22, -15, 0], "RS": [92, 0, 0], "LS": [-50, 0, 25], "RH": [45, 0, 8], "LH": [-45, 0, 8]},
    "clashL": {"Root": [-30, -15, 0], "Neck": [22, 15, 0], "LS": [92, 0, 0], "RS": [-50, 0, 25], "RH": [45, 0, 8], "LH": [-45, 0, 8]},
    "chargeR_A": {"Root": [-35, 15, 0], "Neck": [25, -15, 0], "RS": [85, 0, 6], "LS": [-65, 0, 15], "RH": [38, 0, 4], "LH": [-34, 0, 4]},
    "chargeR_B": {"Root": [-35, 15, 0], "Neck": [25, -15, 0], "RS": [85, 0, 6], "LS": [-65, 0, 15], "RH": [-34, 0, 4], "LH": [38, 0, 4]},
    "chargeL_A": {"Root": [-35, -15, 0], "Neck": [25, 15, 0], "LS": [85, 0, 6], "RS": [-65, 0, 15], "RH": [38, 0, 4], "LH": [-34, 0, 4]},
    "chargeL_B": {"Root": [-35, -15, 0], "Neck": [25, 15, 0], "LS": [85, 0, 6], "RS": [-65, 0, 15], "RH": [-34, 0, 4], "LH": [38, 0, 4]},
    # --- flight (pitch the actor key for horizontal flight)
    "fly_hover": {"Root": [-8, 0, 0], "Neck": [6, 0, 0], "RS": [25, 0, 20], "LS": [25, 0, 20], "RH": [10, 0, 6], "LH": [-25, 0, 6]},
    "fly_hover_b": {"Root": [-6, 0, 0], "Neck": [4, 0, 0], "RS": [32, 0, 24], "LS": [30, 0, 22], "RH": [14, 0, 6], "LH": [-20, 0, 6]},
    "fly_guard": {"Root": [-10, 0, 0], "Neck": [8, 0, 0], "RS": [70, 0, 10], "LS": [80, 0, 6], "RH": [20, 0, 6], "LH": [-30, 0, 6]},
    "fly_forward": {"Root": [0, 0, 0], "Neck": [55, 0, 0], "RS": [170, 0, 8], "LS": [-10, 0, 10], "RH": [-5, 0, 4], "LH": [-15, 0, 4]},
    "fly_dash": {"Root": [0, 0, 0], "Neck": [55, 0, 0], "RS": [-40, 0, 26], "LS": [-40, 0, 26], "RH": [-12, 0, 4], "LH": [-20, 0, 4]},
    "fly_up": {"Root": [0, 0, 0], "Neck": [10, 0, 0], "RS": [175, 0, 6], "LS": [175, 0, 6], "RH": [0, 0, 3], "LH": [-10, 0, 3]},
    # --- mirrored pair dance, authored for the dancer on the LEFT of the pair (partner on his left
    # when both face the camera); the partner plays the same poses with mirror=True
    "pair_dance_ready": {"Root": [0, 0, -10], "Neck": [0, 0, 0], "RS": [0, 0, 88], "LS": [88, 0, -70], "RH": [0, 0, 26], "LH": [0, 0, 4]},
    "pair_dance_step": {"Root": [0, 0, 6], "Neck": [0, 0, 6], "RS": [0, 0, 70], "LS": [80, 0, -60], "RH": [0, 0, 6], "LH": [0, 0, 22]},
    "pair_dance_swing": {"Root": [0, 0, 14], "Neck": [0, 0, 10], "RS": [160, 0, -22], "LS": [160, 0, 22], "RH": [0, 0, 4], "LH": [0, 0, 4]},
    "pair_dance_strike": {"Root": [-4, 0, 18], "Neck": [0, 0, 10], "LS": [0, 0, 92], "RS": [88, 0, -84], "RH": [0, 0, 58], "LH": [0, 0, -4]},
}


def pose(name, **over):
    p = {k: list(v) for k, v in NEUTRAL.items()}
    for k, v in POSES[name].items():
        p[k] = list(v)
    for k, v in over.items():
        p[k] = list(v)
    return p


def pose_from(d):
    p = {k: list(v) for k, v in NEUTRAL.items()}
    for k, v in d.items():
        p[k] = list(v)
    return p


def mirror(p):
    """Left-right mirror: swap limbs, negate twist and roll on the spine and neck."""
    m = {k: list(v) for k, v in p.items()}
    m["RS"], m["LS"] = list(p["LS"]), list(p["RS"])
    m["RH"], m["LH"] = list(p["LH"]), list(p["RH"])
    for k in ("Root", "Neck"):
        m[k] = [p[k][0], -p[k][1], -p[k][2]]
    return m
