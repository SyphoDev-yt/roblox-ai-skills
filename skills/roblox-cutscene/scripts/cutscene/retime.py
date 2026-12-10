"""Retime a finished cutscene: longer shots, slower action, everything kept in sync.

TWO TOOLS, and the lesson of using the wrong one first:

Review note: "the cuts are too quick, everything happens too fast". A whole-timeline slow-down (retime
over everything) was the WRONG reading and was reverted: "I just wanted more content, i.e. it
shouldn't instantly cut away from someone getting flung. It should show them on the floor." The
fix for that is insert_beats(): extra follow-through shots after the payoffs, at normal speed.
retime(only=(t0, t1)) is still right for a passage that should breathe (the slowed clone
sequence was kept). Ask "too fast" = missing beats or slow motion? before stretching anything.
Second correction: a body-on-the-floor shot after EVERY hit made the chain about corpses ("that was
just an example"). Prefer Scene.gap() in the DSL, which opens time AND lets you author action in it,
and vary the beat: the next fighter's wind-up, a turn carried by the camera, the environment
reacting, a look between partners. insert_beats() is camera-only and stays for simple cases.

retime() maps every time in the emitted data through one piecewise-linear warp built from the
shot list (only the shots inside `only` when given):

    a shot of d seconds becomes  max(min_shot, fast * d)      when d <= knee   (1.2 s, 1.5x)
                                 knee * fast + (d - knee) * slow   when d >  knee

so 0.3 s action cuts open up to 1.2 s (and their motion slows with them), while 4 s establishing
shots gain a little air rather than doubling. Inside a shot every time is scaled linearly, so a
punch, its sound, its impact frame and the cut stay where they were relative to each other.

Kept at their authored LENGTH (only their start moves): impact frames, shakes, short flashes
(< 0.4 s) and the hold-like `linger` / `stop` / `life` fields on events: an impact frame that
lasts 0.3 s stops being an impact frame. Physics (fracture chunks, ragdolls) runs in real time
regardless; its shots simply get longer to show it.

    from cutscene.retime import retime
    data = retime(data)                     # on the dict the DSL / an emitter builds
"""
from __future__ import annotations

import bisect


def make_warp(shots, min_shot=1.2, fast=1.5, knee=2.0, slow=1.15, only=None):
    """Return f(t) -> t' from the shot list (each with t0, t1)."""
    src = [shots[0]["t0"]]
    dst = [shots[0]["t0"]]
    for s in shots:
        d = s["t1"] - s["t0"]
        if only and not (s["t0"] >= only[0] - 1e-6 and s["t1"] <= only[1] + 1e-6):
            nd = d
        else:
            nd = max(min_shot, fast * d) if d <= knee else knee * fast + (d - knee) * slow
        src.append(s["t1"])
        dst.append(dst[-1] + nd)

    def f(t):
        if t <= src[0]:
            return dst[0] + (t - src[0])
        if t >= src[-1]:
            return dst[-1] + (t - src[-1])
        i = bisect.bisect_right(src, t) - 1
        a, b = src[i], src[i + 1]
        return dst[i] + (t - a) * (dst[i + 1] - dst[i]) / (b - a) if b > a else dst[i]
    return f


def retime(data, **kw):
    shots = data["camera"]
    f = make_warp(shots, **kw)
    r = lambda x: round(f(x), 3)  # noqa: E731

    def keys(lst):
        for k in lst:
            k["t"] = r(k["t"])

    def span(lst, a="t0", b="t1"):
        for s in lst:
            s[a], s[b] = r(s[a]), r(s[b])

    def start_dur(lst, keep_len):
        for s in lst:
            t0, t1 = s["t"], s["t"] + s["dur"]
            s["t"] = r(t0)
            if not keep_len(s):
                s["dur"] = round(f(t1) - f(t0), 3)

    for a in data["actors"].values():
        keys(a["keys"])
    for grp in ("faces", "looks", "trails"):
        for lst in data.get(grp, {}).values():
            keys(lst)
    for s in shots:
        s["t0"], s["t1"] = r(s["t0"]), r(s["t1"])
        keys(s["keys"])
    start_dur(data.get("shakes", []), lambda s: True)
    start_dur(data.get("impacts", []), lambda s: True)
    start_dur(data.get("flashes", []), lambda s: s["dur"] < 0.4)
    start_dur(data.get("speedlines", []), lambda s: False)
    for grp in ("letterbox", "cards", "subs"):
        span(data.get(grp, []))
    keys(data.get("grade", []))
    keys(data.get("env", []))
    for p in data.get("props", []):
        keys(p["keys"])
    for b in data.get("beams", []):
        span([b])
        keys(b["keys"])
    for m in data.get("mapMoves", []):
        keys(m["keys"])
    keys(data.get("events", []))
    data["duration"] = round(f(data["duration"]), 3)
    return data


def insert_beats(data, beats):
    """Insert follow-through shots at normal speed: each beat = (at, dur, name, keys) where keys are
    camera keys with times RELATIVE to the beat start (0..dur). Everything at or after `at` moves
    later by `dur` (keys, events, overlays, props, beams, shots, the duration); spans that cross
    `at` (a subtitle, a letterbox, a beam) stretch over it. Use it after a fling so the camera stays
    on the body landing and lying there (aim the keys at A(actor, "Torso"): a ragdoll moves).
    Beats are applied latest-first, so every `at` is in the ORIGINAL timeline's time."""
    for at, dur, name, ckeys in sorted(beats, key=lambda b: -b[0]):
        sh = lambda t: round(t + dur, 3) if t >= at - 1e-6 else t  # noqa: E731

        def keys(lst):
            for k in lst:
                k["t"] = sh(k["t"])

        def span(lst, a="t0", b="t1"):
            for x in lst:
                if x[a] >= at - 1e-6:
                    x[a] = sh(x[a])
                x[b] = sh(x[b]) if x[b] > at + 1e-6 else x[b]

        for a in data["actors"].values():
            keys(a["keys"])
        for grp in ("faces", "looks", "trails"):
            for lst in data.get(grp, {}).values():
                keys(lst)
        for x in data["camera"]:
            if x["t0"] >= at - 1e-6:
                x["t0"], x["t1"] = sh(x["t0"]), sh(x["t1"])
                keys(x["keys"])
        for grp in ("shakes", "impacts", "flashes", "speedlines"):
            keys(data.get(grp, []))
        for grp in ("letterbox", "cards", "subs"):
            span(data.get(grp, []))
        keys(data.get("grade", []))
        keys(data.get("env", []))
        for pr in data.get("props", []):
            keys(pr["keys"])
        for b in data.get("beams", []):
            span([b])
            keys(b["keys"])
        for m in data.get("mapMoves", []):
            keys(m["keys"])
        keys(data.get("events", []))
        data["duration"] = round(data["duration"] + dur, 3)
        new = {"name": name, "t0": round(at, 3), "t1": round(at + dur, 3),
               "keys": [dict(k, t=round(at + k["t"], 3)) for k in ckeys]}
        data["camera"].append(new)
        data["camera"].sort(key=lambda x: x["t0"])
        for e in ("events",):
            data[e].sort(key=lambda x: x["t"])
    return data
