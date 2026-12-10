"""Cutscene timeline DSL: write a cutscene as Python, emit the Luau data module the engine plays.

    import sys, os; sys.path.insert(0, os.path.expanduser("~/.claude/skills/roblox-cutscene/scripts"))
    from cutscene.dsl import Scene, A
    sc = Scene("Name", origin=(0, 69.6, 0))
    H = sc.actor("Hero", yaw=-90)
    H.key(0, "fly_hover", -14, y=6)
    sc.static("establish", 0, 3, pos=(...), look=(...), fov=36)
    ...
    sc.emit("runtime/CutsceneData.lua")

Everything is SCREEN TIME. A hit-stop is a hold (`actor.hold(t)` / `sc.hitstop`), slow motion is
slow keys. Positions are studs relative to `origin` (put it on the ground at the stage centre);
an actor's y is the drop/lift of its root from standing height (root sits 3 studs above ground).

Camera targets (pos/look of camera keys, prop positions, beam ends, vfx `at`):
    (x, y, z)                         relative to origin
    A("Hero", "Head", o=(...))        a part's position + a WORLD offset
    A("Hero", "Head", l=(...))        a point in the part's OWN axes (use for eye close-ups)
    P("ClashPoint", o=(...))          a prop's position + offset
Part names: Root, Head (finds hhead or Head), Torso, RHand (Right Arm), LHand (Left Arm), or any
part name in the rig.

What the scene can do (each method has its own docstring):
    actors      actor.key/hold/hide/gait/face/hair/trail/stretch (real rubber limb); actor names "Name#2" reuse the Name rig
    camera      static, move, orbit, ecu (head-local), shot + ck; MOTION: whip, track, spline, handheld
    CONTINUITY  match_cuts (every cut opens with the subject where the eye already is, then glides),
                whip_cut (a matched whip pan hides a big angle change), nomatch (opt a shot out)
    overlays    shake, flash, impact (several styles = several flips), speed, letterbox, card, sub, grade
    world       env_preset/set_env, prop (collide=True to make it solid), beam
    pacing      gap(at, dur) opens screen time mid-timeline for a connective beat you then author
    KITS        load_kits(dir) + fxkit(t, kit, caster=, target=): a whole roblox-vfx Studio kit you built
                (own meshes, textures, debris, the caster's own move animation);
                returns the kit's hits in cutscene time for ragdoll / impact / sfx
    events      sfx, sfxstop, vfx (life= scales particle lifetime), light, debris, afterimage, flare
                (a screen-sized sparkle + light burst: light-speed arrivals),
                hide_prop, map_move (tween: avoid for destruction), timescale
    PHYSICS     gravity, fracture (pre-fractured buildings collapse), physics_prop (cars, signs),
                ragdoll / unragdoll (thrown bodies crumple, then get up on a cut)
    SOUND       load_bank() = your shared, Studio-probed bank (assets/sfx/bank.json); sfx_var() cycles variants
                with pitch jitter so nothing repeats identically
    IMPACT KIT  slam (four impact flips + dust + slam sound), contact (a body into a wall/car),
                dust_cloud (needs DustCloud/DustRing/HitShards recipes in the project's VFX kit)
"""
from __future__ import annotations

import json
import math
import os

from . import poses_r6

# ----------------------------------------------------------------------------- targets


def A(actor, part="Root", o=None, l=None):
    d = {"a": actor, "p": part}
    if o is not None:
        d["o"] = list(o)
    if l is not None:
        d["l"] = list(l)
    return d


def P(prop, o=None):
    d = {"prop": prop}
    if o is not None:
        d["o"] = list(o)
    return d


def _t(spec):
    return spec if isinstance(spec, dict) else list(spec)


def _r(x):
    return round(x, 3)


# ----------------------------------------------------------------------------- actors
class Actor:
    def __init__(self, scene, name, yaw):
        self.scene, self.name, self.yaw = scene, name, yaw
        self.keys, self.faces, self.looks, self.trails = [], [], [], []
        self.stretches = []

    def key(self, t, pose, x, z=0.0, y=0.0, yaw=None, ease="inout", pitch=0.0, roll=0.0, hide=False,
            mirror=False, **over):
        """Pose `pose` (name in the pose library, or a dict) at (x, y, z) at time t.
        mirror=True swaps left/right (for paired moves: one dancer mirrors the other)."""
        if yaw is not None:
            self.yaw = yaw
        p = poses_r6.pose(pose, **over) if isinstance(pose, str) else poses_r6.pose_from(pose)
        if mirror:
            p = poses_r6.mirror(p)
        ref = p
        if isinstance(pose, str) and not over and not mirror:
            # library poses go into data.poseLib once and keys carry only the name (a looped run
            # cycle repeats ~10 poses hundreds of times; inline tables overflowed the 200k module)
            self.scene.pose_lib[pose] = p
            ref = pose
        # compact: positions to 0.01 stud, yaw to 0.1 deg, zero pitch/roll left out (the engine
        # defaults them to 0) - a looped keyframe cycle emits hundreds of these
        k = {"t": _r(t), "pose": ref, "pos": [round(x, 2), round(y, 2), round(z, 2)], "yaw": round(self.yaw, 1), "ease": ease}
        if pitch:
            k["pitch"] = round(pitch, 1)
        if roll:
            k["roll"] = round(roll, 1)
        if hide:
            k["hide"] = True
        self.keys.append(k)
        return self

    def hold(self, t):
        """Freeze the last key until t (hit-stop)."""
        k = dict(self.keys[-1])
        k["t"], k["ease"] = _r(t), "const"
        k.pop("hide", None)
        self.keys.append(k)
        return self

    def hide(self, t0, t1=None):
        """Invisible from t0 (to t1 if given): fused, teleported, not yet arrived."""
        k = dict(self.keys[-1])
        k["t"], k["ease"], k["hide"] = _r(t0), "const", True
        self.keys.append(k)
        if t1 is not None:
            k2 = dict(k)
            k2["t"] = _r(t1)
            self.keys.append(k2)
        return self

    def stretch(self, t0, t1, target, limb="RS", shoot=0.08, retract=0.12):
        """A REAL rubber limb: the actor's own arm (limb RS / LS) lengthens from the shoulder to
        `target` (any target spec; an actor/prop target follows it live), shooting out over `shoot`
        s and snapping back over the last `retract` s. Its pose angles are overridden meanwhile, so
        the stretched arm always runs straight from the shoulder to the hand: never a bar bolted to
        the hand at another angle (review note on v1: "his arm is broken")."""
        self.stretches.append({"t0": _r(t0), "t1": _r(t1), "limb": limb, "target": _t(target),
                               "shoot": shoot, "retract": retract})
        return self

    def face(self, t, expr):
        self.faces.append({"t": _r(t), "id": self.scene.face_id(self.name, expr)})
        return self

    def hair(self, t, color=None):
        """Recolour every part with 'hair' in its name (None restores): a transformation."""
        self.looks.append({"t": _r(t), "hair": list(color) if color else None})
        return self

    def trail(self, t, on=True, color=(255, 230, 120)):
        self.trails.append({"t": _r(t), "on": on, "color": list(color)})
        return self

    def gait(self, t0, t1, x0, x1, poses, step, z0=0.0, z1=None, y0=0.0, y1=None, final=None, final_ease="out", **kw):
        """Alternate poses every `step` seconds while travelling: walks, runs, flight strokes."""
        z1 = z0 if z1 is None else z1
        y1 = y0 if y1 is None else y1
        n = max(1, int(round((t1 - t0) / step)))
        for i in range(n + 1):
            f = i / n
            t = t0 + (t1 - t0) * f
            x, z, y = x0 + (x1 - x0) * f, z0 + (z1 - z0) * f, y0 + (y1 - y0) * f
            if i == n and final:
                self.key(t, final, x, z, y, ease=final_ease, **kw)
            else:
                self.key(t, poses[i % len(poses)], x, z, y, ease="linear", **kw)
        return self


# ----------------------------------------------------------------------------- the scene
class Scene:
    def __init__(self, name, origin, cam_side=None):
        self.name, self.origin = name, list(origin)
        self.actors = {}
        self.shots, self.events, self.shakes, self.flashes = [], [], [], []
        self.impacts, self.speedlines, self.letterboxes, self.cards = [], [], [], []
        self.grades, self.props, self.beams, self.subs, self.env = [], [], [], [], []
        self.env_presets, self.sounds_map, self.line_images, self.face_ids = {}, {}, {}, {}
        self.map_moves = []
        self.face_layers = {}   # actor -> True: its face is a fixed decal, expressions are overlays
        self.pose_lib = {}      # name -> pose table, referenced by name from actor keys
        self.cut_match = None   # {"dur": 0.5, "max": 22}: collocate the subject across every cut
        self.whips = []         # matched whip-pan transitions on chosen cuts
        self.base_grade = {"b": 0.03, "c": 0.12, "s": 0.15, "tint": [255, 240, 225]}
        # which local x side of each actor's head faces the cameras (for ecu); set per project
        self.cam_side = cam_side or {}
        self.duration = None
        self.kit_info = {}      # roblox-vfx Studio kits read by load_kits(): name -> duration, target_at, hits

    # --- sound bank and the impact kit (lessons of several review rounds, packaged so no
    #     timeline re-invents them)
    HITS = ("hit_a", "hit_c", "hit_b", "hit_d", "heavy_hit")
    BOOMS = ("impact_boom", "boom_heavy", "thump", "shock_short", "boom_storm")
    COLLAPSES = ("collapse_b", "collapse_c", "collapse")
    GLASS = ("glass_b", "glass_c", "glass")
    RUBBLE = ("rubble", "rubble_b", "debris")
    DUST = (165, 150, 130)

    def load_bank(self, override=None, path=None):
        """Your shared sound bank, reused by every cutscene: `path`, else the skill's
        assets/sfx/bank.json. The pack ships no bank: build one with the roblox-sfx skill (its
        manifest.json format: {"sounds": [{"role", "id", "volume", "looped"}]}), every id probed in
        Studio (IsLoaded + measured length) and its title read by hand. Give it signature sounds
        (aura_burst, aura_hum, barrage, sword_clang, poof, teleport_zip, car_crash...) plus the
        variant families the impact kit uses (Scene.HITS, BOOMS, COLLAPSES, GLASS, RUBBLE, and
        ground_slam / ground_slam_b). Project manifests loaded after it can add or replace roles.
        With no bank this prints a note and the cutscene plays without those sounds."""
        here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        path = path or os.path.join(here, "assets", "sfx", "bank.json")
        if not os.path.exists(path):
            print(f"note: no sound bank at {path}: build one with roblox-sfx (see load_bank's docstring); "
                  "sounds that are not loaded are skipped at play time")
            return
        self.load_sounds(path, override=override)

    def sfx_var(self, t, roles, volume=None, spread=0.07, id=None):
        """Play one of `roles`, cycling through them, with a pitch jitter that changes every call:
        never the same sound at the same pitch twice in a row (repetition is the first thing a viewer hears)."""
        roles = [roles] if isinstance(roles, str) else list(roles)
        self._var = getattr(self, "_var", {})
        i = self._var.get(tuple(roles), 0)
        self._var[tuple(roles)] = i + 1
        pitch = round(1.0 + (((i * 0.618) % 1.0) - 0.5) * 2 * spread, 3)
        self.sfx(t, roles[i % len(roles)], volume=volume, pitch=pitch, id=id)

    def dust_cloud(self, t, at, size=3.0, life=1.3, tint=None):
        """A billowing cloud where a body hits something: a DustCloud burst, a second one rising a
        beat later, a ring on the ground. Keep size ~2-4 near the camera (white toon smoke at 6-8
        whited out whole shots). Needs DustCloud and DustRing recipes in the project's VFXKit (make
        them with roblox-vfx into vfx/recipes, then re-emit VFXKit); without them nothing shows."""
        tint = tint or self.DUST
        at = list(at)
        self.vfx(t, "DustCloud", at=at, scale=size, life=life, tint=tint)
        self.vfx(t + 0.25, "DustCloud", at=(at[0], at[1] + size * 0.6, at[2]), scale=size * 0.7, life=life, tint=tint)
        self.vfx(t, "DustRing", at=(at[0], 1, at[2]), scale=size * 2.0)

    def slam(self, t, at, size=2.6, tint=None):
        """A body driven into the ground: four impact-frame flips, flash, vertical shake, a slam
        sound + a boom (variants), a dust cloud and rubble settling after."""
        self.impact(t + 0.01, 0.24, ("wb", "bw", "red", "bw"))
        self.flash(t + 0.01, 0.2, 0.6)
        self.shake(t, 0.9, 3.6, "v")
        self.sfx_var(t, ("ground_slam", "ground_slam_b"))
        self.sfx_var(t, self.BOOMS)
        self.dust_cloud(t + 0.03, at, size=size, tint=tint)
        self.sfx_var(t + 0.5, self.RUBBLE, volume=0.6)

    def contact(self, t, at, size=3.5, glass=True):
        """A body meeting a wall or vehicle AT the measured point: a short impact flip, shards, a
        dust cloud, a boom + collapse (+ glass), rubble a beat later. Pair it with fracture() or
        physics_prop() at the same t, and ragdoll() for the body."""
        self.impact(t + 0.01, 0.1, ("bw", "wb"))
        self.vfx(t, "HitShards", at=list(at), scale=8, life=0.6)
        self.dust_cloud(t + 0.05, at, size=size)
        self.debris(t, at, count=26, speed=30, dir=(0, 0.6, 0), size=(0.4, 1.4), seed=int(t * 10))
        self.sfx_var(t, self.BOOMS)
        self.sfx_var(t, self.COLLAPSES)
        if glass:
            self.sfx_var(t + 0.03, self.GLASS, volume=0.8)
        self.sfx_var(t + 0.6, self.RUBBLE, volume=0.7)
        self.shake(t, 0.7, 2.4)

    # --- cast
    def actor(self, name, yaw):
        a = Actor(self, name, yaw)
        self.actors[name] = a
        return a

    def face_id(self, actor, expr):
        if expr in ("neutral", "none", "") and self.face_layers.get(actor.split("#")[0]):
            return ""          # layered face: no overlay, just the fixed face
        key = f"{actor.split('#')[0].lower()}_{expr}"   # "Hero#3" (a clone) wears Hero's faces
        if key not in self.face_ids:
            raise KeyError(f"no face id for {key}; run faces.py + upload_images.py first")
        return self.face_ids[key]

    # --- ids
    def load_ids(self, path, into="faces"):
        """Read a 'name id' per line file (from upload_images.py)."""
        out = {}
        for line in open(path, encoding="utf-8"):
            if line.strip():
                k, v = line.split()
                out[k] = "rbxassetid://" + v
        if into == "faces":
            self.face_ids.update(out)
        return out

    def load_lines(self, path):
        ids = self.load_ids(path, into=None)
        self.line_images = {"radial": [ids[k] for k in sorted(ids) if "radial" in k],
                            "horizontal": [ids[k] for k in sorted(ids) if "horizontal" in k]}

    def load_sounds(self, manifest_path, override=None):
        """roblox-sfx manifest.json -> sounds table. override = {role: asset_id} for bad picks."""
        m = json.load(open(manifest_path, encoding="utf-8"))
        for s in m["sounds"]:
            sid = (override or {}).get(s["role"], s["id"])
            entry = {"id": f"rbxassetid://{sid}", "volume": s["volume"], "looped": s.get("looped", s.get("loop", False))}
            if s.get("start_offset_s"):
                entry["start"] = s["start_offset_s"]   # leading silence the engine skips (TimePosition)
            self.sounds_map[s["role"]] = entry

    # --- camera
    def shot(self, name, t0, t1, keys):
        self.shots.append({"name": name, "t0": _r(t0), "t1": _r(t1), "keys": keys})

    @staticmethod
    def ck(t, pos, look, fov, ease="inout", roll=0.0, blur=0.0):
        return {"t": _r(t), "pos": _t(pos), "look": _t(look), "fov": fov, "ease": ease, "roll": roll, "blur": blur}

    def static(self, name, t0, t1, pos, look, fov, roll=0.0, blur=0.0):
        self.shot(name, t0, t1, [self.ck(t0, pos, look, fov, roll=roll, blur=blur),
                                 self.ck(t1, pos, look, fov, roll=roll, blur=blur)])

    def move(self, name, t0, t1, pos0, look0, fov0, pos1, look1, fov1, ease="inout", roll0=0.0, roll1=0.0, blur=0.0):
        self.shot(name, t0, t1, [self.ck(t0, pos0, look0, fov0, roll=roll0, blur=blur),
                                 self.ck(t1, pos1, look1, fov1, ease=ease, roll=roll1, blur=blur)])

    def orbit(self, name, t0, t1, center, r, h, a0, a1, fov, look=None, n=30, blur=0.0, roll=0.0):
        """Circle `center` at radius r and absolute height h (relative to origin); a=0 is -Z
        (south), 90 is +X. Crossing the 180 line is legal while the camera visibly travels."""
        keys = []
        for i in range(n + 1):
            f = i / n
            e = f * f * (3 - 2 * f)
            a = math.radians(a0 + (a1 - a0) * e)
            pos = (center[0] + r * math.sin(a), h, center[2] - r * math.cos(a))
            keys.append(self.ck(t0 + (t1 - t0) * f, pos, look or center, fov, ease="linear", blur=blur, roll=roll))
        self.shot(name, t0, t1, keys)

    def ecu(self, name, t0, t1, actor, fov0, fov1, side=1.1, dist=3.4, eye=0.1, blur=0.6, pop=False, roll=0.0):
        """Eye close-up framed in the HEAD's own axes, so a tilted head keeps its eyes in frame.
        side > 0 moves toward the actor's camera side (set Scene.cam_side[actor] = +1 or -1:
        which of the head's local x directions faces your cameras)."""
        sx = self.cam_side.get(actor, 1.0) * side
        pos, look = A(actor, "Head", l=(sx, eye, -dist)), A(actor, "Head", l=(0, eye, 0))
        if pop:
            self.shot(name, t0, t1, [self.ck(t0, pos, look, fov0, blur=blur, roll=roll),
                                     self.ck(t0 + 0.22, pos, look, fov1, ease="pop", blur=blur, roll=roll),
                                     self.ck(t1, pos, look, fov1 * 0.96, blur=blur, roll=roll)])
        else:
            self.move(name, t0, t1, pos, look, fov0, pos, look, fov1, blur=blur, roll0=roll, roll1=roll)

    # --- camera MOTION (review note: "the camera movements are slow and linear, there is no flow").
    #     Two-key `move`s at ease inout read as a slideshow; chases want whips, constant-speed
    #     tracking and ease-out moves, with few locked-off shots. Use these.
    def whip(self, name, t0, t1, pos, look_from, look_to, fov0, fov1=None, snap=0.2, roll=0.0, blur=0.8, lines=True):
        """Whip pan: rips from look_from to look_to in `snap` s with an OVERSHOOT that settles (ease
        'back'), motion blur on the snap, then a slow drift. Pair it with the next shot whipping the
        other way (projectile follow -> reverse whip) or carrying on in the same direction."""
        fov1 = fov0 if fov1 is None else fov1
        self.shot(name, t0, t1, [self.ck(t0, pos, look_from, fov0, blur=blur, roll=roll * 0.2),
                                 self.ck(t0 + snap, pos, look_to, fov1, ease="back", roll=roll),
                                 self.ck(t1, pos, look_to, fov1 * 0.96, ease="out", roll=roll * 0.5)])
        if lines:
            self.speed(t0, snap + 0.05, "horizontal", 0.25)

    def track(self, name, t0, t1, actor, off0, off1=None, look=(0, 0, 0), fov0=40, fov1=None, roll0=0.0,
              roll1=None, part="Torso", step=0.15, look_part=None):
        """Tracking camera LOCKED to a moving actor: pos = part + world offset (easing off0 -> off1), look =
        part + `look`. The targets follow the actor every frame (A() is live), so keys only carry the
        offset/fov/roll drift (every 0.15 s); the camera moves at the actor's own speed (constant-speed
        tracking) while the offset slides it round them."""
        off1 = off0 if off1 is None else off1
        fov1 = fov0 if fov1 is None else fov1
        roll1 = roll0 if roll1 is None else roll1
        n = max(2, int(round((t1 - t0) / step)))
        keys = []
        for i in range(n + 1):
            u = i / n
            e = u * u * (3 - 2 * u)
            o = tuple(off0[k] + (off1[k] - off0[k]) * e for k in range(3))
            keys.append(self.ck(t0 + (t1 - t0) * u, A(actor, part, o=o), A(actor, look_part or part, o=look),
                                fov0 + (fov1 - fov0) * e, ease="linear", roll=roll0 + (roll1 - roll0) * e))
        self.shot(name, t0, t1, keys)

    def spline(self, name, t0, t1, pts, look, fovs, rolls=None, n=None, shape="inout"):
        """Curved camera move: Catmull-Rom through absolute points (cranes, arcs, fly-throughs). `look`
        is one target spec, or a list of absolute points (one per point). `shape` eases the whole
        travel: inout (a crane), out (fast start, settles), linear."""
        rolls = rolls or [0.0] * len(pts)
        n = n or max(8, int((t1 - t0) / 0.1))
        P_ = [pts[0]] + list(pts) + [pts[-1]]
        L_ = None
        if isinstance(look, list):
            L_ = [look[0]] + list(look) + [look[-1]]

        def cr(p0, p1, p2, p3, u):
            return tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * u + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u
                                + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u * u * u) for k in range(3))

        def ease(u):
            return {"inout": u * u * (3 - 2 * u), "out": 1 - (1 - u) ** 3, "in": u ** 3}.get(shape, u)

        segs = len(pts) - 1
        keys = []
        for i in range(n + 1):
            g = ease(i / n) * segs
            j = min(segs - 1, int(g))
            u = g - j
            pos = cr(P_[j], P_[j + 1], P_[j + 2], P_[j + 3], u)
            lk = cr(L_[j], L_[j + 1], L_[j + 2], L_[j + 3], u) if L_ else look
            fov = fovs[j] + (fovs[j + 1] - fovs[j]) * u
            roll = rolls[j] + (rolls[j + 1] - rolls[j]) * u
            keys.append(self.ck(t0 + (t1 - t0) * i / n, pos, lk, fov, ease="linear", roll=roll))
        self.shot(name, t0, t1, keys)

    def match_cuts(self, dur=0.5, max_deg=22):
        """CUT CONTINUITY: every incoming shot opens with its subject exactly where the outgoing
        subject was on screen, then glides into its own framing over `dur` s. Editors keep the point of
        interest in the same screen area across a cut (Murch's eye trace; eye-tracking studies find a
        collocated subject is re-found fastest); one cutscene jumped a median 0.31 screen widths per cut and
        the review said the characters looked like they teleported. Opt a shot out with nomatch(name)."""
        self.cut_match = {"dur": dur, "max": max_deg}

    def nomatch(self, *names):
        for s in self.shots:
            if s["name"] in names:
                s["nomatch"] = True

    def whip_cut(self, t, direction=1, dur=0.14, deg=38):
        """A matched whip pan ON the cut at t: the outgoing shot rips sideways (direction +1 = toward
        screen left) in its last `dur` s, the incoming one arrives still moving the same way, with
        horizontal speed lines; the cut hides in the motion. For angle changes too big to collocate."""
        self.whips.append({"t": _r(t), "dir": direction, "dur": dur, "deg": deg})
        self.speed(t - dur, dur * 2, "horizontal", 0.32)

    def handheld(self, t0, t1, amp=0.3, freq=1.3):
        """Constant low-frequency drift (degrees): the operator's hands. Under every tracking shot and
        most statics in action; a locked-off frame in a chase reads as a still."""
        self.shakes.append({"t": _r(t0), "dur": _r(t1 - t0), "amp": amp, "axis": "both", "freq": freq, "hold": True})

    # --- overlays and spans
    def shake(self, t, dur, amp, axis="both", freq=22):
        self.shakes.append({"t": _r(t), "dur": dur, "amp": amp, "axis": axis, "freq": freq})

    def flash(self, t, dur, peak, color=(255, 255, 255), shape="out"):
        """shape: "out" (snap on, fade off), "in" (fade on), "hold" (full peak for dur: a hard cut)."""
        self.flashes.append({"t": _r(t), "dur": dur, "peak": peak, "color": list(color), "shape": shape})

    def impact(self, t, dur, styles=("wb",)):
        """Anime impact frame: silhouettes over flat colour. Styles: wb, bw, red. 2-8 frames."""
        self.impacts.append({"t": _r(t), "dur": dur, "styles": list(styles)})

    def speed(self, t, dur, kind="radial", alpha=0.35, color=(255, 255, 255)):
        self.speedlines.append({"t": _r(t), "dur": dur, "kind": kind, "alpha": alpha, "color": list(color)})

    def letterbox(self, t0, t1):
        self.letterboxes.append({"t0": t0, "t1": t1})

    def card(self, t0, t1, text, side, sub=""):
        self.cards.append({"t0": t0, "t1": t1, "text": text, "side": side, "sub": sub})

    def sub(self, t0, t1, text, who=None, color="FFD24A"):
        """Subtitle line (bottom centre). Keep lines short: they are read during action."""
        s = {"t0": t0, "t1": t1, "text": text}
        if who:
            s["who"], s["color"] = who, color
        self.subs.append(s)

    def grade(self, t, ease="inout", **kw):
        g = dict(self.grades[-1] if self.grades else self.base_grade)
        g.update({k: (list(v) if isinstance(v, tuple) else v) for k, v in kw.items()})
        g["t"], g["ease"] = _r(t), ease
        self.grades.append(g)

    def env_preset(self, name, lighting=None, atmosphere=None, sky=None, terrain=None):
        """Lighting / Atmosphere / Sky / Terrain (WaterColor...) property sets, applied by
        `set_env` in play mode and restored at cleanup. Colours as (r,g,b)."""
        conv = lambda d: {k: (list(v) if isinstance(v, tuple) else v) for k, v in (d or {}).items()}
        self.env_presets[name] = {"lighting": conv(lighting), "atmosphere": conv(atmosphere), "sky": conv(sky),
                                  "terrain": conv(terrain)}

    def set_env(self, t, preset):
        self.env.append({"t": _r(t), "preset": preset})

    def hitstop(self, actors, t0, t1):
        for a in actors:
            a.hold(t1)

    # --- props and beams
    def prop(self, name, size, color, keys, shape="Block", material="SmoothPlastic", collide=False):
        """keys: [{t, pos(spec), size?, alpha?, color?, rot? or look(spec)?, ease?, hide?}]."""
        for k in keys:
            k["t"] = _r(k["t"])
            k["pos"] = _t(k["pos"])
            if "look" in k:
                k["look"] = _t(k["look"])
            for f in ("size", "color", "rot"):
                if f in k:
                    k[f] = list(k[f])
        pr = {"name": name, "size": list(size), "color": list(color), "shape": shape, "material": material, "keys": keys}
        if collide:
            pr["collide"] = True
        self.props.append(pr)

    def beam(self, name, t0, t1, frm, to, color, keys, core=(255, 255, 255), head_scale=1.6):
        """Energy wave from `frm` growing toward `to`. keys: [{t, frac 0..1, r radius, a alpha}].
        Two beams aimed at one shared prop make a beam struggle: key that prop's position."""
        self.beams.append({"name": name, "t0": _r(t0), "t1": _r(t1), "from": _t(frm), "to": _t(to),
                           "color": list(color), "core": list(core), "headScale": head_scale,
                           "keys": [dict(k, t=_r(k["t"])) for k in keys]})

    # --- fire-once events
    def _ev(self, t, kind, **kw):
        e = {"t": _r(t), "kind": kind}
        for k, v in kw.items():
            if v is None:
                continue
            e[k] = list(v) if isinstance(v, tuple) else v
        self.events.append(e)

    def sfx(self, t, name, volume=None, pitch=None, id=None):
        self._ev(t, "sfx", name=name, volume=volume, pitch=pitch, id=id)

    def sfxstop(self, t, id):
        self._ev(t, "sfxstop", id=id)

    def vfx(self, t, name, action="emit", at=None, a=None, p=None, offset=None, scale=None, tint=None,
            mult=None, id=None, linger=None, life=None):
        """VFXKit effect. action: emit (burst), on (continuous, needs id), off. Place it with
        at=<target spec> or a=<actor>, p=<part>, offset=<local offset>. life scales particle
        lifetime: a big hit ring at full life lingers into the NEXT shot and, near that shot's
        camera, washes the whole frame (measured: 1.5 s later it tinted an OTS shot cyan)."""
        self._ev(t, "vfx", name=name, action=action, at=_t(at) if at is not None else None, a=a, p=p,
                 offset=offset, scale=scale, tint=tint, mult=mult, id=id, linger=linger, life=life)

    def debris(self, t, at, count=16, speed=36, dir=(0, 1, 0), spread=0.8, size=(0.3, 1.1), seed=7,
               color=(120, 124, 138)):
        self._ev(t, "debris", at=_t(at), count=count, speed=speed, dir=dir, spread=spread, size=size,
                 seed=seed, color=color)

    def light(self, t, id, a=None, p=None, color=(255, 255, 255), brightness=1.6, range=7, action="on", at=None):
        """PointLight on an actor part (a, p), or at a fixed point `at` (any target spec). Off with
        action="off" and the same id."""
        self._ev(t, "light", id=id, a=a, p=p, color=color, brightness=brightness, range=range, action=action,
                 at=_t(at) if at is not None else None)

    def afterimage(self, t, actor, color=(255, 230, 120), life=0.35):
        self._ev(t, "afterimage", a=actor, color=color, life=life)

    def flare(self, t, image, at=None, a=None, p="Torso", size=9.0, life=0.45, spin=50, color=(255, 255, 255),
              light=(255, 214, 110), light_peak=9, range=18, bright=2.5, px=None, to_cam=2.5):
        """A camera-facing sparkle (BillboardGui, unlit) that snaps open and shrinks away over `life`
        s, with a PointLight burst: a light-speed arrival or departure. `image` = rbxassetid string;
        at a fixed point `at` or on an actor part (a, p) where it is at time t. px = peak size in
        screen pixels (constant whatever the camera distance; size in studs is used otherwise);
        to_cam = studs drawn toward the camera so a body at the point does not hide it."""
        self._ev(t, "flare", image=image, at=list(at) if at else None, a=a, p=p, size=size, life=life, spin=spin,
                 color=color, light=light, lightPeak=light_peak, range=range, bright=bright, px=px, toCam=to_cam)

    def hide_prop(self, t, asset, near):
        """Hide a map prop (kit asset id substring) nearest to (x, z): it shattered."""
        self._ev(t, "hide", asset=asset, near=list(near))

    def fracture(self, t, asset, near, at, power=60, radius=12, dir=None, topple=None, loosen=None, slump=None,
                 density=None, seed=11):
        """PHYSICAL destruction: swap the map prop nearest (x, z) for its pre-fractured chunks
        (scripts/fracture/fracture.py + install_fractures.lua) and let Roblox physics bring it down.
        `at` is the impact point (put it ON the surface the body hits: measure it with a raycast);
        chunks within `radius` fly away from it at up to `power` studs/s (blended with `dir`),
        the rest fall only where nothing holds them up. `topple` (x, y, z) adds velocity per unit
        height to tip the upper floors over; `loosen` 0..1 shoves every chunk so it crumbles;
        `slump` (studs/s, ~16) drops every chunk above the hit so the floors over the hole fall in
        (without it Voronoi chunks stack stably and a hit reads as a hole, not a collapse).
        Simulation, not a pure function of t: judge it on a recording."""
        self._ev(t, "fracture", asset=asset, near=list(near), at=_t(at), power=power, radius=radius, dir=dir,
                 topple=topple, loosen=loosen, slump=slump, density=density, seed=seed)

    # --- roblox-vfx Studio kits (sim-authored, polished, own meshes/textures)
    def load_kits(self, kit_dir):
        """Read every roblox-vfx Studio kit (<kit_dir>/*.luau, made by `node sim/studio_kit.js`) for
        its DURATION, TARGET_AT (where the move expects the target's torso, effect space: the
        ground under the caster, facing -Z) and the times of its hits. fxkit() then checks the
        staging and returns those hits in cutscene time. Copy kits in with scripts/kits.py."""
        import glob
        import re
        num = r"(-?[0-9.]+)"
        for f in sorted(glob.glob(os.path.join(kit_dir, "*.luau"))):
            src = open(f, encoding="utf-8").read()
            m = re.search(r'local M = \{NAME = "([^"]+)", DURATION = ([0-9.]+)\}', src)
            if not m:
                continue
            name = os.path.splitext(os.path.basename(f))[0]
            ta = re.search(rf"M\.TARGET_AT = Vector3\.new\({num}, {num}, {num}\)", src)
            hits = []
            for h in re.finditer(r"task\.delay\(([0-9.]+), function\(\) if h\.onHit then h\.onHit\(\{([^}]*)\}", src):
                body = h.group(2)
                rx = re.search(r'reaction = "([^"]+)"', body)
                kn = re.search(rf"knock = Vector3\.new\({num}, {num}, {num}\)", body)
                hits.append({"t": float(h.group(1)), "reaction": rx.group(1) if rx else None,
                             "knock": [float(v) for v in kn.groups()] if kn else None})
            # world dims (roblox-vfx {"do": "world"}: Lighting.ExposureCompensation tweens, a
            # style's "dim the world, not the effect"); `+ x` once kits.py add made them relative
            dims = [{"t": float(d.group(1)), "time": float(d.group(2)), "exposure": float(d.group(4))}
                    for d in re.finditer(r"task\.delay\(([0-9.]+), function\(\) (?:if h\.dim [^;]*then return end; )?"
                                         r"TweenService:Create\(Lighting, TweenInfo\.new\(([0-9.]+)[^)]*\), "
                                         rf"\{{ExposureCompensation = (\(h\.exposureBase or 0\) \+ )?{num}\}}", src)]
            dims.sort(key=lambda d: d["t"])
            # the kit's own BloomEffect (screen=false drops it; the engine plays it as CutsceneKitBloom)
            bloom = None
            bm = re.search(r'(I\[\d+\]) = Instance\.new\("BloomEffect"\)(.*?)\1:SetAttribute\("InLighting", true\)', src, re.S)
            if bm:
                bloom = {k: float(v) for k, v in re.findall(rf'soft\(I\[\d+\], "(Intensity|Size|Threshold)", {num}\)', bm.group(2))}
            self.kit_info[name] = {
                "dims": dims, "dim_relative": "(h.exposureBase or 0) + " in src, "bloom": bloom or None,
                "name": m.group(1), "duration": float(m.group(2)),
                "target_at": [float(v) for v in ta.groups()] if ta else None,
                "rig": "M.RIG = " in src, "hits": hits,
                "textures": len(re.findall(r'"sim:[^"]+"', src.split("M.NEEDS = ", 1)[1].split("meshes =", 1)[0]))
                if "M.NEEDS = " in src else 0,
                "actors": bool(re.search(r"M\.ACTORS = \{\s*\{", src)),
            }
        return self.kit_info

    def _actor_pos(self, name, t):
        """Keyed root position of an actor at t (origin-relative, linear between keys): staging checks only."""
        ac = self.actors.get(name)
        if not ac or not ac.keys:
            return None
        ks = sorted(ac.keys, key=lambda k: k["t"])
        if t <= ks[0]["t"]:
            return ks[0]["pos"]
        for a, b in zip(ks, ks[1:]):
            if a["t"] <= t <= b["t"]:
                f = 0 if b["t"] == a["t"] else (t - a["t"]) / (b["t"] - a["t"])
                return [a["pos"][i] + (b["pos"][i] - a["pos"][i]) * f for i in range(3)]
        return ks[-1]["pos"]

    def fxkit(self, t, kit, caster=None, target=None, at=None, face=None, yaw=None, turn=None, neutral_grade=False,
              dim=True, bloom=True):
        """Play a roblox-vfx Studio kit (a whole move: meshes, textures, emitters, debris, and with
        `caster` the move's own body animation) at time t. The CUTSCENE keeps the camera, grade,
        shake and impact frames: the kit is spawned with screen=false, so author those here.

        Placement (the kit's effect space = a ground point facing -Z):
          caster="Hero"  the effect sits on the ground under Hero's root, and Hero's BODY is the
                         kit's for its duration + 0.7 s (the kit drives HumanoidRootPart and
                         Motor6D.Transform; the timeline's keys for Hero are ignored meanwhile and
                         resume afterwards: hand back on a cut or key the pose the move ends in)
          at=<target>    any target spec for the ground point instead (no caster: effect only)
          face=<target>  the direction the move fires (default: the target actor's root, else yaw)
          yaw=deg        a scene-relative heading when nothing is faced (0 = scene -Z)
          turn=deg       extra turn of the whole effect space after facing, for a kit authored to
                         fire along another axis (a sim study's caster facing -90 fires along X)
        target="Rival"  gets the kit's Highlights and "@target" copies. Hits never move it: the
                         returned hits (cutscene time) are where to put sc.ragdoll / impact / sfx.
        neutral_grade=True  the colour grade goes neutral for the move and comes back after it. Use
                         it for a kit of unlit drawn frames whose colours are chosen exactly (the
                         cutscene's grade would shift them).
        dim=True         the kit's own world dims play ("dim the world, not the effect";
                         Lighting.ExposureCompensation, relative to the scene's once kits.py add patched
                         the kit) and exposure eases back when the kit ends. dim=False skips them (a
                         night env preset already dark enough). The returned "dims" are in cutscene time.
        bloom=True       the kit's own BloomEffect (e.g. Threshold 2.8 so white bodies don't bloom
                         to mush) replaces the place's blooms for the move, then they come back.
        Needs load_kits() first. Edit-mode previews do not show kits (judge them in the vfx sim,
        then on a recording)."""
        if kit not in self.kit_info:
            raise ValueError(f"fxkit: unknown kit {kit!r} (load_kits() the project's kits/ first; have {sorted(self.kit_info)})")
        info = self.kit_info[kit]
        cn = caster.name if hasattr(caster, "name") else caster
        tn = target.name if hasattr(target, "name") else target
        if cn is None and at is None:
            raise ValueError("fxkit: give caster= or at=")
        if info["rig"] and cn is None:
            print(f"warning: kit {kit} animates a caster (M.RIG) but fxkit has no caster: only its effects play")
        if info["actors"]:
            print(f"warning: kit {kit} spawns actor copies; copies of another rig look in ReplicatedStorage.Showcase.Cast")
        if cn and tn and info["target_at"]:
            pc, pt = self._actor_pos(cn, t), self._actor_pos(tn, t)
            if pc and pt:
                want = math.hypot(info["target_at"][0], info["target_at"][2])
                got = math.hypot(pt[0] - pc[0], pt[2] - pc[2])
                if abs(got - want) > 2.5:
                    print(f"warning: fxkit {kit} at {t}: {tn} is {got:.1f} studs from {cn}, the kit expects "
                          f"{want:.1f} (TARGET_AT {info['target_at']}): "
                          + ("its hits will land in the air" if info["hits"] else
                             f"it is aimed {want:.0f} studs out and will {'overshoot' if got < want else 'stop short of'} {tn}"))
        if face is None and tn:
            face = A(tn, "Root")
        if info.get("textures", 0) > 100 and not neutral_grade:
            print(f"warning: kit {kit} carries {info['textures']} textures (a drawn flipbook?): "
                  f"pass neutral_grade=True so the grade does not shift its drawn colours")
        if neutral_grade:
            def active(at_t):
                past = [g for g in sorted(self.grades, key=lambda g: g["t"]) if g["t"] <= at_t + 1e-6]
                g = dict(past[-1] if past else self.base_grade)
                g.pop("t", None); g.pop("ease", None)
                return g
            before, end = active(t - 0.06), t + info["duration"]
            after = active(end + 0.3)
            neutral = {"b": 0, "c": 0, "s": 0, "tint": [255, 255, 255]}
            self.grades += [dict(before, t=_r(t - 0.06), ease="linear"), dict(neutral, t=_r(t), ease="linear"),
                            dict(neutral, t=_r(end), ease="linear"), dict(after, t=_r(end + 0.3), ease="inout")]
        dims = info.get("dims") or []
        if dims and dim and not info.get("dim_relative"):
            print(f"warning: kit {kit} dims the world to FIXED exposures (ignores the scene's env): copy it in "
                  f"with scripts/kits.py add so its dims are relative and dim=False can switch them off")
        if not info["hits"] and tn:
            print(f"note: kit {kit} has no hit events (drawn flipbook kits usually don't): time {tn}'s reaction by eye"
                  + (f"; its darkest dim (the climax) is at {_r(t + min(dims, key=lambda d: d['exposure'])['t'])}" if dims else ""))
        self._ev(t, "kit", kit=kit, caster=cn, target=tn, at=_t(at) if at is not None else None,
                 face=_t(face) if face is not None else None, yaw=yaw, turn=turn, dur=info["duration"],
                 dim=bool(dim), undim=bool(dim and dims and dims[-1]["exposure"] != 0),
                 bloom=info.get("bloom") if bloom else None)
        return {"t": _r(t), "end": _r(t + info["duration"]), "release": _r(t + info["duration"] + 0.7),
                "hits": [dict(h, t=_r(t + h["t"])) for h in info["hits"]],
                "dims": [dict(d, t=_r(t + d["t"])) for d in dims] if dim else []}

    def ragdoll(self, t, actor, vel=(0, 0, 0), spin=None):
        """From t the actor is a physics ragdoll (limited ball-socket joints, colliding limbs) thrown
        with `vel` (studs/s) and `spin` (rad/s). Use it at the CONTACT: keyframe the flight so the
        body hits exactly where it should, then let physics crumple it against the bus or wall and
        drop it to the floor. Later keyframes for the actor are ignored (faces still change), so
        aftermath shots of it must aim at the actor (A(...)) rather than a fixed spot."""
        self._ev(t, "ragdoll", a=actor.name if hasattr(actor, "name") else actor, vel=vel, spin=spin)

    def unragdoll(self, t, actor):
        """Hand a ragdolled actor back to its keyframes. Put it ON A CUT: the body snaps from where
        physics left it to the keyed pose (a knocked-down fighter who gets up again)."""
        self._ev(t, "unragdoll", a=actor.name if hasattr(actor, "name") else actor)

    def gravity(self, t, g=70):
        """Client gravity from t (restored at the end). Roblox's 196.2 studs/s^2 drops a 40-stud
        building in under a second, which reads as a toy; ~60-80 gives collapses real weight."""
        self._ev(t, "gravity", g=g)

    def physics_prop(self, t, asset, near, vel=None, ang=None, push=None, at=None, density=None, lift=None):
        """A whole prop (car, bus, billboard) becomes a physics body: launched with `vel` (+ `ang`
        spin, rad/s), or by an impulse `push` (velocity change) applied at the point `at`, so it
        rolls and tumbles the way the hit turns it. Gravity and collisions do the rest. `ang`
        (rad/s) about world X tips a prop's top toward +Z when positive. `lift` (default 0.35)
        raises it off the ground first: kit props sit slightly in the terrain and get pinned."""
        self._ev(t, "physics", asset=asset, near=list(near), vel=vel, ang=ang, push=push,
                 at=_t(at) if at is not None else None, density=density, lift=lift)

    def map_move(self, asset, near, keys):
        """Animate a real prop of the set (kit asset id substring, nearest to local (x, z)): topple a
        tower, flip a car, cave a shop in. keys: [{t, dpos (x,y,z), drot (deg, world axes about the
        prop's base centre), ease}]. Start with a zero key so it sits still until the hit.
        +X rotation tips the top toward +Z; +Z rotation tips it toward -X."""
        ks = []
        for k in keys:
            ks.append({"t": _r(k["t"]), "dpos": list(k.get("dpos", (0, 0, 0))), "drot": list(k.get("drot", (0, 0, 0))),
                       "ease": k.get("ease", "inout")})
        self.map_moves.append({"asset": asset, "near": list(near), "keys": sorted(ks, key=lambda k: k["t"])})

    def timescale(self, t, scale):
        """Particle TimeScale for slow-motion beats (1 restores)."""
        self._ev(t, "timescale", scale=scale)

    def gap(self, at, dur):
        """Open `dur` seconds of empty screen time at `at`: everything already authored at or after
        `at` moves later (keys, faces, shots, overlays, spans that cross `at` stretch, props, beams,
        events, the duration). Then author the connective beat INTO the hole with the normal API, at
        times at..at+dur: a reaction, the next fighter winding up, a turn carried by the camera.
        Open several latest-first, each filled right after it opens: an earlier gap then moves the
        later beat's content along with everything else, so every `at` stays in authored time.
        (Review note: hits that jump straight to the next hit feel jumpy; the fix is VARIED connective
        beats between them, not the same follow-through shot after every one.)"""
        eps = 1e-6
        sh = lambda t: _r(t + dur) if t >= at - eps else t  # noqa: E731

        def keys(lst):
            for k in lst:
                k["t"] = sh(k["t"])

        def spans(lst, a="t0", b="t1"):
            for x in lst:
                if x[a] >= at - eps:
                    x[a] = sh(x[a])
                if x[b] > at + eps:
                    x[b] = _r(x[b] + dur)

        for ac in self.actors.values():
            for lst in (ac.keys, ac.faces, ac.looks, ac.trails):
                keys(lst)
            spans(ac.stretches)
        for s in self.shots:
            if s["t0"] >= at - eps:
                s["t0"], s["t1"] = sh(s["t0"]), sh(s["t1"])
                keys(s["keys"])
        for lst in (self.shakes, self.flashes, self.impacts, self.speedlines, self.grades, self.env, self.events):
            keys(lst)
        spans(self.letterboxes)
        spans(self.cards)
        spans(self.subs)
        for p in self.props:
            keys(p["keys"])
        for b in self.beams:
            spans([b])
            keys(b["keys"])
        for m in self.map_moves:
            keys(m["keys"])
        if self.duration is not None:
            self.duration = _r(self.duration + dur)
        return self

    # --- emit
    def validate(self):
        self.shots.sort(key=lambda s: s["t0"])
        for a, b in zip(self.shots, self.shots[1:]):
            if abs(a["t1"] - b["t0"]) > 1e-6:
                raise ValueError(f"shots must tile the timeline: {a['name']} ends {a['t1']}, {b['name']} starts {b['t0']}")
        for s in self.shots:
            if s["t1"] - s["t0"] < 0.2:
                print(f"warning: shot {s['name']} is {s['t1'] - s['t0']:.2f}s (under 0.2s reads as a glitch)")
        return self

    def data(self):
        def _carry(keys):
            # yaw and ease left out when they repeat the previous key's (the engine carries them
            # forward at load): a looped run cycle repeats both hundreds of times (a 75 s chase hit
            # 199k of the 200k ModuleScript cap)
            out, py, pe = [], None, None
            for k in keys:
                c = dict(k)
                if c.get("yaw") == py:
                    c.pop("yaw", None)
                else:
                    py = c.get("yaw")
                if c.get("ease") == pe:
                    c.pop("ease", None)
                else:
                    pe = c.get("ease")
                out.append(c)
            return out

        self.validate()
        for a in self.actors.values():
            a.keys.sort(key=lambda k: k["t"])
            for lst in (a.faces, a.looks, a.trails):
                lst.sort(key=lambda e: e["t"])
        self.events.sort(key=lambda e: e["t"])
        self.env.sort(key=lambda e: e["t"])
        for p in self.props:
            p["keys"].sort(key=lambda k: k["t"])
        duration = self.duration or self.shots[-1]["t1"]
        imgs = [i for i in self.face_ids.values() if i] + [i for v in self.line_images.values() for i in v]
        # event images too (a flare's star): not preloaded, the first one played while still loading
        # FIRST in the queue: a first flare fired 4.5 s in, before a 40-image preload got to it
        imgs = sorted({e["image"] for e in self.events if isinstance(e.get("image"), str) and e["image"]}) + imgs
        return {
            "name": self.name, "origin": self.origin, "duration": duration,
            "actors": {n: {"keys": _carry(a.keys)} for n, a in self.actors.items()},
            "faces": {n: a.faces for n, a in self.actors.items()},
            "looks": {n: a.looks for n, a in self.actors.items() if a.looks},
            "trails": {n: a.trails for n, a in self.actors.items() if a.trails},
            "camera": self.shots, "shakes": self.shakes, "flashes": self.flashes, "impacts": self.impacts,
            "speedlines": self.speedlines, "letterbox": self.letterboxes, "cards": self.cards,
            "subs": self.subs, "faceLayers": dict(self.face_layers),
            "stretch": {n: a.stretches for n, a in self.actors.items() if a.stretches},
            "poseLib": dict(self.pose_lib),
            "cutMatch": self.cut_match, "whips": self.whips,
            "grade": self.grades or [dict(self.base_grade, t=0, ease="inout")],
            "props": self.props, "beams": self.beams, "events": self.events, "mapMoves": self.map_moves,
            "env": self.env, "envPresets": self.env_presets,
            "sounds": self.sounds_map, "lineImages": self.line_images or {"radial": [], "horizontal": []},
            "images": imgs,
            "kits": sorted({e["kit"] for e in self.events if e["kind"] == "kit"}),
        }

    def emit(self, out_lua, out_json=None):
        data = self.data()
        if getattr(self, "beats", None):          # follow-through shots: (at, dur, name, keys rel. 0..dur)
            from .retime import insert_beats
            data = insert_beats(data, self.beats)
        if getattr(self, "retime_opts", None) is not None:   # e.g. {"only": (t0, t1)} to slow one passage
            from .retime import retime
            data = retime(data, **self.retime_opts)
        src = ("--!nocheck\n-- GENERATED by the cutscene timeline. Edit the timeline, not this file.\nreturn "
               + lua(data) + "\n")
        os.makedirs(os.path.dirname(os.path.abspath(out_lua)), exist_ok=True)
        open(out_lua, "w", encoding="utf-8", newline="\n").write(src)
        # the kits this cutscene plays, for scripts/luau/install_kits.lua
        json.dump(data["kits"], open(os.path.join(os.path.dirname(os.path.abspath(out_lua)), "kits.json"), "w"))
        if out_json:
            json.dump(data, open(out_json, "w"), indent=1)
        n_keys = sum(len(a.keys) for a in self.actors.values())
        print(f"{out_lua}: {len(src)} chars, {len(self.shots)} shots, {n_keys} pose keys, "
              f"{len(self.events)} events, {data['duration']}s")
        if len(src) > 190000:
            print("WARNING: over ~190k chars; a ModuleScript Source caps at 200k. Split the data.")
        for s in data["camera"]:
            print(f"  {s['t0']:6.2f}-{s['t1']:6.2f}  {s['t1'] - s['t0']:4.2f}s  {s['name']}")
        return data


def lua(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "nil"
    if isinstance(v, (int, float)):
        r = round(float(v), 4)
        return str(int(r)) if r == int(r) else repr(r)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (list, tuple)):
        return "{" + ", ".join(lua(x) for x in v) + "}"
    if isinstance(v, dict):
        items = []
        for k, x in v.items():
            if x is None:
                continue
            key = k if k.isidentifier() else f"[{json.dumps(k)}]"
            items.append(f"{key} = {lua(x)}")
        return "{" + ", ".join(items) + "}"
    raise TypeError(type(v))
