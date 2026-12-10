#!/usr/bin/env python3
"""roblox-liveops: the contract, the generated config and the gates.

    liveops.py init     --dir <game>            write design/liveops.json full of TODOs
    liveops.py install  --dir <game> [--force]  copy the Luau modules + specs into the project
    liveops.py validate --dir <game>            the contract is complete and inside Roblox's limits
    liveops.py gen      --dir <game> [--check]  design/liveops.json -> src/shared/Config/Liveops.luau
    liveops.py mailbox  --dir <game>            print the edit-mode mailbox installer (run it via execute_luau, then SAVE)
    liveops.py check    --dir <game> [--release] validate + gen --check + wiring + stores + changes log
                                               (--release also fails on any open policy HOLD)
    liveops.py review   --dir <game> --dashboard export.csv|.json [--feedback raw.json]
                                               -> liveops/review_<date>.md (largest drops, notes there, sim there)
    liveops.py change   --dir <game> --step Funnel.Key --hypothesis ... --edit "File.Path a -> b" --predict ...
                                               log ONE change in liveops/changes.md (refused while one is unmeasured)

Everything here runs headless in about a second. None of it proves an event
reached Roblox: analytics only send from a PUBLISHED place's server, so the last
check is always a fresh-profile run on a published place with View Events open.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review  # noqa: E402  (stage 6: review + change log)
import shop  # noqa: E402  (stage 4: the shop section, odds and policy holds)

SKILL = Path(__file__).resolve().parents[1]
TEMPLATES = SKILL / "templates"
CONFIG_OUT = Path("src/shared/Config/Liveops.luau")

# Roblox limits (Creator Docs, analytics event-types page, checked 2026-10-15)
MAX_FUNNELS = 10           # recurring/progression funnels, onboarding excluded
MAX_STEPS = 100
MAX_CUSTOM_EVENTS = 100
MAX_CURRENCIES = 5         # the economy page says 5, the limits table 10: take the stricter
MAX_TX_TYPES = 20          # more are grouped as "Other"
KEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

INSTALL = {
    "luau/FunnelLedger.luau": "src/shared/Core/FunnelLedger.luau",
    "luau/FeedbackRules.luau": "src/shared/Core/FeedbackRules.luau",
    "luau/StoreNames.luau": "src/shared/Core/StoreNames.luau",
    "luau/tests/FunnelLedger.spec.luau": "tests/FunnelLedger.spec.luau",
    "luau/tests/FeedbackRules.spec.luau": "tests/FeedbackRules.spec.luau",
    "luau/tests/StoreNames.spec.luau": "tests/StoreNames.spec.luau",
    "luau/Analytics.luau": "src/server/Liveops/Analytics.luau",
    "luau/Feedback.luau": "src/server/Liveops/Feedback.luau",
    "luau/FeedbackClient.luau": "src/client/Liveops/FeedbackClient.luau",
    # stage 2: contextual tutorials (inert while liveops.json tutorials is declined)
    "luau/ContextualTutorials.luau": "src/shared/Core/ContextualTutorials.luau",
    "luau/tests/ContextualTutorials.spec.luau": "tests/ContextualTutorials.spec.luau",
    "luau/Tutorials.luau": "src/server/Liveops/Tutorials.luau",
    "luau/TutorialClient.luau": "src/client/Liveops/TutorialClient.luau",
}

# stage 2 trigger expressions: "<var> <op> <literal>" joined by "and". Pure by
# construction: no calls, no fields, no strings - just declared state variables
# compared with numbers or booleans. Compiled to {var, op, value} for the Luau.
TERM_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*(>=|<=|==|~=|!=|>|<)\s*(-?\d+(?:\.\d+)?|true|false)\s*$")
MAX_TERMS = 4
TUTORIAL_LIMITS = {"title": 32, "body": 96, "list": 30}  # body: 3 lines on a 520px card at the 11pt phone floor


# ----------------------------------------------------------------------------- io

def load(game: Path) -> dict:
    p = game / "design" / "liveops.json"
    if not p.exists():
        sys.exit(f"no {p}: run `liveops.py init --dir {game}` first")
    return json.loads(p.read_text(encoding="utf-8"))


def write_lf(path: Path, text: str) -> None:
    # newline="\n": Python's text mode on Windows writes CRLF, and stylua/rojo
    # then see a different file from the one --check compares against
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def dump_luau_config(game: Path, rel: str) -> dict:
    """Read a data-only Luau config module through lune, so a model reads the
    numbers the game ships, never a copy of them."""
    # cwd = the game: an Aftman-managed lune runs only under the aftman.toml that pins it
    out = subprocess.run(["lune", "run", str(SKILL / "scripts" / "config_dump.luau"), str(game / rel)],
                         capture_output=True, text=True, encoding="utf-8", cwd=game)
    if out.returncode != 0:
        sys.exit(f"lune could not load {rel}:\n{out.stderr[-1500:]}")
    return json.loads(out.stdout)


def resolve_keys_from(game: Path, spec: str, cache: dict) -> list[str]:
    """'GameConfig.Zones[].id' -> every Zones[i].id in src/shared/Config/GameConfig.luau."""
    m = re.match(r"^(\w+)\.([\w.]+)\[\]\.(\w+)$", spec)
    if not m:
        raise ValueError(f"keys_from '{spec}' must look like Module.Path[].field")
    module, path, field = m.groups()
    if module not in cache:
        cache[module] = dump_luau_config(game, f"src/shared/Config/{module}.luau")
    node = cache[module]
    for seg in path.split("."):
        node = node[seg]
    return [str(item[field]) for item in node]


# ----------------------------------------------------------------------------- validate

def todos(node, path="") -> list[str]:
    found = []
    if isinstance(node, str) and node.startswith("TODO"):
        found.append(path or "(root)")
    elif isinstance(node, dict):
        for k, v in node.items():
            if not k.startswith("_"):
                found += todos(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            found += todos(v, f"{path}[{i}]")
    return found


def funnel_steps(game: Path, f: dict, cache: dict) -> list[dict]:
    """A funnel's steps, expanding keys_from (a dynamic funnel keyed by a config list)."""
    if "keys_from" in f:
        targets = f.get("targets_min", {})
        return [{"key": k, "name": k, "target_min": targets.get(k)}
                for k in resolve_keys_from(game, f["keys_from"], cache)]
    return f["steps"]


def compile_expr(expr, state_vars) -> tuple[list[dict], list[str]]:
    """'eggs >= 1 and inBattle == false' -> [{var, op, value}, ...] and errors."""
    if not isinstance(expr, str) or not expr.strip():
        return [], ["must be a non-empty expression string"]
    terms = re.split(r"\s+and\s+", expr.strip())
    out, errs = [], []
    if len(terms) > MAX_TERMS:
        errs.append(f"'{expr}' has {len(terms)} terms; keep to {MAX_TERMS}")
    for t in terms:
        m = TERM_RE.match(t)
        if not m:
            errs.append(f"'{t}' is not '<var> <op> <number|true|false>' (no calls, fields, strings or 'or')")
            continue
        var, op, lit = m.groups()
        op = "~=" if op == "!=" else op
        if var not in state_vars:
            errs.append(f"'{var}' is not declared in tutorials.state")
        if lit in ("true", "false"):
            if op not in ("==", "~="):
                errs.append(f"'{t}': a boolean only takes == or ~=")
            value = lit == "true"
        else:
            value = float(lit) if "." in lit else int(lit)
        out.append({"var": var, "op": op, "value": value})
    return out, errs


# Roblox's monetisation guidance: no urgent or pressured wording, least of all
# to a young audience ("BUY BEFORE IT'S GONE!" -> "Open Shop")
URGENT = re.compile(r"\b(now|hurry|last chance|before it'?s gone|limited time|only \d+ left|act fast|don'?t miss)\b", re.I)


def validate_tutorials(c: dict) -> list[str]:
    t = c.get("tutorials")
    if not isinstance(t, dict):
        return []
    errs: list[str] = []
    for k in ("screen", "min_gap_s", "after_step", "card_seconds", "state", "list"):
        if k not in t:
            errs.append(f"tutorials.{k} is missing")
    if errs:
        return errs
    keys = [s["key"] for s in c["onboarding"]["steps"]]
    if t["after_step"] not in keys:
        errs.append(f"tutorials.after_step '{t['after_step']}' is not an onboarding step")
    if not isinstance(t["min_gap_s"], (int, float)) or t["min_gap_s"] < 10:
        errs.append("tutorials.min_gap_s must be a number >= 10 (one thing at a time)")
    if not isinstance(t["card_seconds"], (int, float)) or not 3 <= t["card_seconds"] <= 30:
        errs.append("tutorials.card_seconds must be 3-30")
    if not KEY_RE.match(str(t["screen"])):
        errs.append("tutorials.screen must be a ScreenGui name")
    sv = t["state"]
    if not isinstance(sv, dict) or not sv:
        errs.append("tutorials.state must map each variable to what it means")
        sv = {}
    for v in sv:
        if not KEY_RE.match(v):
            errs.append(f"tutorials.state '{v}' must be an identifier")
    for i, e in enumerate(t.get("pause_when", [])):
        errs += [f"tutorials.pause_when[{i}]: {x}" for x in compile_expr(e, sv)[1]]
    lst = t["list"]
    if not isinstance(lst, list) or not lst:
        errs.append("tutorials.list is empty: decline the stage instead")
        return errs
    if len(lst) > TUTORIAL_LIMITS["list"]:
        errs.append(f"{len(lst)} tutorials; keep to {TUTORIAL_LIMITS['list']}")
    seen = set()
    for tu in lst:
        k = tu.get("key", "")
        where = f"tutorials.list[{k or '?'}]"
        if not KEY_RE.match(k):
            errs.append(f"{where}: key must be an identifier")
        if k in seen:
            errs.append(f"{where}: duplicate key")
        seen.add(k)
        errs += [f"{where}.when: {x}" for x in compile_expr(tu.get("when"), sv)[1]]
        for f in ("title", "body"):
            txt = tu.get(f)
            if not isinstance(txt, str) or not txt.strip():
                errs.append(f"{where}.{f} is empty")
            elif len(txt) > TUTORIAL_LIMITS[f]:
                errs.append(f"{where}.{f} is {len(txt)} chars; the card fits {TUTORIAL_LIMITS[f]}")
            elif URGENT.search(txt):
                errs.append(f"{where}.{f} uses pressure wording ('{URGENT.search(txt).group(0)}')")
    used = {cnd["var"] for tu in lst for cnd in compile_expr(tu.get("when"), sv)[0]}
    used |= {cnd["var"] for e in t.get("pause_when", []) for cnd in compile_expr(e, sv)[0]}
    for v in sorted(set(sv) - used):
        errs.append(f"tutorials.state '{v}' is declared but no trigger uses it")
    return errs


def validate(game: Path, c: dict, quiet=False) -> list[str]:
    errs: list[str] = []
    errs += [f"TODO left at {t}" for t in todos(c)]
    if errs:
        return errs  # the rest is noise until the contract is filled in
    cache: dict = {}

    place = c["place"]
    if not isinstance(place.get("live_place_id"), int) or place["live_place_id"] <= 0:
        errs.append("place.live_place_id must be the real published place id (an integer > 0)")
    if place.get("test_place_id") == place.get("live_place_id"):
        errs.append("place.test_place_id must not be the live place")
    if not place.get("studio_suffix") or not place.get("test_suffix"):
        errs.append("place.studio_suffix and place.test_suffix must be non-empty")

    stores = c["stores"]
    for k, v in stores.items():
        if not KEY_RE.match(k) or not isinstance(v, str) or not v:
            errs.append(f"stores.{k} must be a non-empty store name")
        elif len(v) + max(len(place["studio_suffix"]), len(place["test_suffix"])) > 50:
            errs.append(f"stores.{k} '{v}' + suffix is over the 50-character DataStore name limit")

    for k, v in c.get("shared_stores", {}).items():
        if not KEY_RE.match(k) or not isinstance(v, str) or not v:
            errs.append(f"shared_stores.{k} must be a non-empty store name")
        if k in stores:
            errs.append(f"{k} is in both stores and shared_stores")

    ob = c["onboarding"]
    steps = ob["steps"]
    keys = [s["key"] for s in steps]
    if not steps or steps[0]["key"] != "Join":
        errs.append("onboarding.steps[0] must be Join (Analytics.join logs it)")
    if len(steps) > ob["max_steps"]:
        errs.append(f"onboarding has {len(steps)} steps, budget is {ob['max_steps']}: cut steps, "
                    "teach the rest with contextual tutorials (stage 2)")
    if ob["payout_step"] not in keys:
        errs.append(f"onboarding.payout_step '{ob['payout_step']}' is not a step")
    else:
        pay = steps[keys.index(ob["payout_step"])]
        if pay.get("target_s", 0) > ob["budget_seconds"]:
            errs.append(f"payout step targets {pay['target_s']} s, budget is {ob['budget_seconds']} s")
    last = -1
    for s in steps:
        if not KEY_RE.match(s["key"]):
            errs.append(f"onboarding key '{s['key']}' must be an identifier")
        t = s.get("target_s")
        if not isinstance(t, (int, float)):
            errs.append(f"onboarding step {s['key']} needs a numeric target_s")
        elif t < last:
            errs.append(f"onboarding step {s['key']} targets {t} s, before the step above it")
        else:
            last = t
    if len(set(keys)) != len(keys):
        errs.append("onboarding keys must be unique")

    funnels = c["funnels"]
    if len(funnels) > MAX_FUNNELS:
        errs.append(f"{len(funnels)} funnels, Roblox allows {MAX_FUNNELS}")
    names = [f["name"] for f in funnels]
    if len(set(names)) != len(names):
        errs.append("funnel names must be unique")
    for f in funnels:
        if not KEY_RE.match(f["name"]):
            errs.append(f"funnel name '{f['name']}' must be an identifier")
        try:
            fs = funnel_steps(game, f, cache)
        except (ValueError, KeyError) as e:
            errs.append(f"funnel {f['name']}: {e}")
            continue
        if not fs:
            errs.append(f"funnel {f['name']} has no steps")
        if len(fs) > MAX_STEPS:
            errs.append(f"funnel {f['name']} has {len(fs)} steps, Roblox allows {MAX_STEPS}")
        fk = [s["key"] for s in fs]
        if len(set(fk)) != len(fk):
            errs.append(f"funnel {f['name']} has duplicate keys")
        if not any(isinstance(s.get("target_min"), (int, float)) for s in fs):
            errs.append(f"funnel {f['name']} has no target_min anywhere: pacing has nothing to check")

    cur = c["currencies"]
    if len(cur) > MAX_CURRENCIES:
        errs.append(f"{len(cur)} currencies; keep to {MAX_CURRENCIES} (Roblox's economy dashboard)")
    if len(c["transaction_types"]) > MAX_TX_TYPES:
        errs.append(f"over {MAX_TX_TYPES} transaction types: the rest show as Other")
    if len(c["custom_events"]) > MAX_CUSTOM_EVENTS:
        errs.append(f"over {MAX_CUSTOM_EVENTS} custom event names")
    for n in cur + c["custom_events"]:
        if not KEY_RE.match(n):
            errs.append(f"'{n}' must be an identifier")

    fb = c["feedback"]
    if fb["enabled"]:
        if fb["store"] not in stores:
            errs.append(f"feedback.store '{fb['store']}' is not in stores")
        pos = fb.get("position")
        if not (isinstance(pos, list) and len(pos) == 3 and all(isinstance(v, (int, float)) for v in pos)):
            errs.append("feedback.position must be [x, y, z]")
        if not (0 < fb["min_chars"] < fb["max_chars"] <= 1000):
            errs.append("feedback min_chars/max_chars out of range")

    pc = c["pacing"]
    if pc["gate_strategy"] not in pc["strategies"]:
        errs.append("pacing.gate_strategy must be one of pacing.strategies")
    if not (game / pc["model"]).exists():
        errs.append(f"pacing.model {pc['model']} does not exist (write the game's pace model, see references/pacing.md)")

    for opt in ("tutorials", "shop"):
        v = c.get(opt)
        if isinstance(v, str) and not v.startswith("declined:"):
            errs.append(f"{opt} must be a section or 'declined: <reason>'")
    errs += validate_tutorials(c)
    if isinstance(c.get("shop"), dict):
        errs += shop.validate(game, c, dump_luau_config)[0]
    return errs


# ----------------------------------------------------------------------------- gen

def lua(v, ind=1) -> str:
    pad, pad0 = "\t" * ind, "\t" * (ind - 1)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        if not v:
            return "{}"
        return "{\n" + "".join(f"{pad}{lua(x, ind + 1)},\n" for x in v) + pad0 + "}"
    if isinstance(v, dict):
        if not v:
            return "{}"
        return "{\n" + "".join(f"{pad}{k} = {lua(x, ind + 1)},\n" for k, x in v.items()) + pad0 + "}"
    raise TypeError(type(v))


def render_tutorials(c: dict) -> dict:
    t = c.get("tutorials")
    if not isinstance(t, dict):
        return {"enabled": False, "screen": "", "minGapSeconds": 0, "afterStep": "",
                "cardSeconds": 0, "tickSeconds": 5, "stateVars": [], "pauseWhen": [], "list": []}
    sv = t["state"]
    return {
        "enabled": True,
        "screen": t["screen"],
        "minGapSeconds": t["min_gap_s"],
        "afterStep": t["after_step"],
        "cardSeconds": t["card_seconds"],
        "tickSeconds": t.get("tick_seconds", 5),
        "stateVars": sorted(sv),
        "pauseWhen": [compile_expr(e, sv)[0] for e in t.get("pause_when", [])],
        "list": [{"key": tu["key"], "when": compile_expr(tu["when"], sv)[0],
                  "title": tu["title"], "body": tu["body"]} for tu in t["list"]],
    }


def render_config(game: Path, c: dict) -> str:
    cache: dict = {}
    place, fb = c["place"], c["feedback"]
    data = {
        "Place": {
            "livePlaceId": place["live_place_id"],
            "testPlaceId": place["test_place_id"],
            "studioSuffix": place["studio_suffix"],
            "testSuffix": place["test_suffix"],
            "analyticsOnTestPlace": place["analytics_on_test_place"],
        },
        "Stores": c["stores"],
        "SharedStores": c.get("shared_stores", {}),
        "Onboarding": [{"key": s["key"], "name": s["name"]} for s in c["onboarding"]["steps"]],
        "Funnels": [{"name": f["name"], "steps": [{"key": s["key"], "name": s["name"]}
                                                    for s in funnel_steps(game, f, cache)]}
                    for f in c["funnels"]],
        "Currencies": c["currencies"],
        "TransactionTypes": c["transaction_types"],
        "CustomEvents": c["custom_events"],
        "Feedback": {
            "enabled": fb["enabled"], "store": fb["store"], "mailboxName": fb["mailbox_name"],
            "screen": fb["screen"], "minChars": fb["min_chars"], "maxChars": fb["max_chars"],
            "cooldownSeconds": fb["cooldown_seconds"], "thanksText": fb["thanks_text"],
            "promptHint": fb["prompt_hint"],
        },
        "Tutorials": render_tutorials(c),
    }
    return ("--!strict\n"
            "-- GENERATED FILE - DO NOT EDIT BY HAND.\n"
            "-- Source: design/liveops.json (roblox-liveops)\n"
            "-- Regenerate: python ~/.claude/skills/roblox-liveops/scripts/liveops.py gen --dir <game>\n"
            "-- `liveops.py check` fails if this file and the contract have drifted apart.\n\n"
            f"local Liveops = {lua(data)}\n\nreturn Liveops\n")


def stylua_format(game: Path, text: str) -> str:
    """Format exactly as the project's own stylua would, so --check is stable."""
    try:
        p = subprocess.run(["stylua", "-", "--stdin-filepath", str(game / CONFIG_OUT)], input=text,
                           capture_output=True, text=True, encoding="utf-8", cwd=game)
        if p.returncode == 0 and p.stdout:
            return p.stdout
    except FileNotFoundError:
        pass
    return text


def gen(game: Path, c: dict, check: bool) -> list[str]:
    text = stylua_format(game, render_config(game, c))
    out = game / CONFIG_OUT
    if check:
        if not out.exists():
            return [f"{CONFIG_OUT} missing: run liveops.py gen"]
        if out.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
            return [f"{CONFIG_OUT} is out of date with design/liveops.json: run liveops.py gen"]
        return []
    write_lf(out, text)
    print(f"wrote {CONFIG_OUT}")
    return []


# ----------------------------------------------------------------------------- wiring

def source_files(game: Path):
    for p in sorted((game / "src").rglob("*.luau")):
        rel = p.relative_to(game).as_posix()
        if rel in (CONFIG_OUT.as_posix(),) or rel.endswith("/Liveops/Analytics.luau"):
            continue
        yield rel, p.read_text(encoding="utf-8")


def wiring(game: Path, c: dict) -> list[str]:
    """Every declared step/currency/event has a literal call site, and every
    literal call site names something declared. A declared step nothing fires
    reads on the dashboard as a 100% conversion, which is worse than no data."""
    errs: list[str] = []
    cache: dict = {}
    files = list(source_files(game))
    blob = "\n".join(t for _, t in files)

    called_ob = set(re.findall(r'Analytics\.onboarding\(\s*[^,()]+,\s*"(\w+)"\s*\)', blob))
    declared_ob = [s["key"] for s in c["onboarding"]["steps"]]
    for k in declared_ob[1:]:  # Join is logged by Analytics.join itself
        if k not in called_ob:
            errs.append(f'onboarding step {k}: no Analytics.onboarding(player, "{k}") anywhere in src/')
    for k in called_ob - set(declared_ob):
        errs.append(f'Analytics.onboarding(..., "{k}") names an undeclared step')

    step_calls = re.findall(r'Analytics\.step\(\s*[^,()]+,\s*"(\w+)"\s*,\s*([^)]+?)\s*\)', blob)
    by_funnel: dict[str, set] = {}
    dynamic_sites: set = set()
    for funnel, arg in step_calls:
        lit = re.fullmatch(r'"(\w+)"', arg)
        if lit:
            by_funnel.setdefault(funnel, set()).add(lit.group(1))
        else:
            dynamic_sites.add(funnel)
    declared_f = {f["name"]: f for f in c["funnels"]}
    for name, f in declared_f.items():
        if "keys_from" in f:
            if name not in dynamic_sites and name not in by_funnel:
                errs.append(f'funnel {name}: no Analytics.step(player, "{name}", ...) anywhere in src/')
            continue
        for s in funnel_steps(game, f, cache):
            if s["key"] not in by_funnel.get(name, set()) and name not in dynamic_sites:
                errs.append(f'funnel {name} step {s["key"]}: no Analytics.step(player, "{name}", "{s["key"]}")')
    for funnel in set(by_funnel) | dynamic_sites:
        if funnel not in declared_f:
            errs.append(f'Analytics.step(..., "{funnel}", ...) names an undeclared funnel')
        elif "keys_from" not in declared_f[funnel]:
            keys = {s["key"] for s in funnel_steps(game, declared_f[funnel], cache)}
            for k in by_funnel.get(funnel, set()) - keys:
                errs.append(f'Analytics.step(..., "{funnel}", "{k}") names an undeclared step')

    used_cur = set(re.findall(r'Analytics\.economy\(\s*[^,()]+,\s*"(?:source|sink)"\s*,\s*"(\w+)"', blob))
    for cur in c["currencies"]:
        if cur not in used_cur:
            errs.append(f'currency {cur}: no Analytics.economy(player, ..., "{cur}", ...) anywhere in src/')
    for cur in used_cur - set(c["currencies"]):
        errs.append(f'Analytics.economy names undeclared currency "{cur}"')
    flows = re.findall(r'Analytics\.economy\(\s*[^,()]+,\s*"(source|sink)"\s*,\s*"(\w+)"', blob)
    for cur in c["currencies"]:
        kinds = {fl for fl, cc in flows if cc == cur}
        if kinds and kinds != {"source", "sink"}:
            errs.append(f"currency {cur} is only ever a {kinds.pop()}: the economy chart needs both sides")

    used_ev = set(re.findall(r'Analytics\.custom\(\s*[^,()]+,\s*"(\w+)"', blob))
    for ev in c["custom_events"]:
        if ev not in used_ev:
            errs.append(f"custom event {ev}: never logged")
    if c["feedback"]["enabled"] and not calls(files, "Feedback.start"):
        errs.append("feedback.enabled but nothing calls Feedback.start(...)")
    if c["feedback"]["enabled"] and not calls(files, "FeedbackClient.start"):
        errs.append("feedback.enabled but nothing calls FeedbackClient.start(...)")
    if "Analytics.join(" not in blob:
        errs.append("nothing calls Analytics.join(player, save, hasProgress) when a save loads")
    errs += tutorial_wiring(game, c, files)
    return errs


def calls(files, fn: str) -> list[str]:
    """Files that CALL `fn` - not the module that defines it, not a comment."""
    pat = re.compile(rf"(?<!function )(?<![\w.]){re.escape(fn)}\(")
    return [rel for rel, txt in files if pat.search(strip_comments(txt))]


def tutorial_wiring(game: Path, c: dict, files) -> list[str]:
    """Tutorials are started on both sides and poked on every save push, every
    state variable is set by name in the file that starts them, and the card
    screen has its parts."""
    t = c.get("tutorials")
    if not isinstance(t, dict):
        return []
    errs = []
    starters = set(calls(files, "Tutorials.start"))
    starter = [(rel, txt) for rel, txt in files if rel in starters]
    if not starter:
        errs.append("tutorials are declared but nothing calls Tutorials.start({...})")
    if not calls(files, "TutorialClient.start"):
        errs.append("tutorials are declared but nothing calls TutorialClient.start({...})")
    if not calls(files, "Tutorials.poke"):
        errs.append("nothing calls Tutorials.poke(player): wire it to the save's push hook")
    for rel, txt in starter:
        body = strip_comments(txt)
        for v in t["state"]:
            if not re.search(rf"\b{v}\s*=", body):
                errs.append(f"{rel}: tutorials.state '{v}' is never set (state() needs '{v} = ...')")
    ui = game / "src" / "ui" / f"{t['screen']}.model.json"
    if not ui.exists():
        errs.append(f"src/ui/{t['screen']}.model.json missing: build the card with the game's roblox-ui builder")
    else:
        txt = ui.read_text(encoding="utf-8")
        for need in ("TutorialTitle", "TutorialBody", "TutorialOkButton"):
            if f'"{need}"' not in txt:
                errs.append(f"src/ui/{t['screen']}.model.json has no {need}")
    return errs


# ----------------------------------------------------------------------------- stores

OPENERS = re.compile(r"(GetDataStore|GetOrderedDataStore|ProfileStore\.New|GetSortedMap|GetQueue)\s*\(\s*([^,)]*)")


def strip_comments(text: str) -> str:
    """Drop Luau comments (block and line) so a store named in prose is not a hit."""
    text = re.sub(r"--\[(=*)\[.*?\]\1\]", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"--[^\n]*", "", text)


def stores_gate(game: Path, c: dict) -> list[str]:
    """A test place or a Studio session must never be able to open a live store.
    Every opener takes its name through StoreNames.name (per-place copies) or
    from Liveops.SharedStores (data written OUTSIDE the game - e.g. a Discord
    bot's allow-list - that every place reads the same), and no store name is
    typed anywhere but design/liveops.json."""
    errs: list[str] = []
    names = set(c["stores"].values()) | set(c.get("shared_stores", {}).values())
    suffixed = {n + c["place"]["studio_suffix"] for n in c["stores"].values()} | \
               {n + c["place"]["test_suffix"] for n in c["stores"].values()}
    for rel, raw in source_files(game):
        if rel.endswith("/Vendor/ProfileStore.luau") or "/Packages/" in rel:
            continue
        text = strip_comments(raw)
        for m in OPENERS.finditer(text):
            arg = m.group(2).strip()
            line = text[: m.start()].count("\n") + 1
            if arg.startswith(('"', "'", "`")):
                errs.append(f"{rel}:{line} opens a store by literal name {arg}: "
                            "use StoreNames.name(Liveops.Stores.X, ...) or Liveops.SharedStores.X")
            elif "StoreNames.name" not in text and "Liveops.SharedStores" not in text:
                errs.append(f"{rel}:{line} opens a store but the file uses neither StoreNames.name "
                            "nor Liveops.SharedStores")
        for n in names | suffixed:
            if f'"{n}"' in text:
                line = text[: text.index(f'"{n}"')].count("\n") + 1
                errs.append(f'{rel}:{line} types the store name "{n}": it belongs only in design/liveops.json')
    return errs


# ----------------------------------------------------------------------------- commands

def cmd_init(game: Path) -> int:
    dst = game / "design" / "liveops.json"
    if dst.exists():
        print(f"{dst} exists; not overwritten")
        return 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEMPLATES / "liveops.json", dst)
    (game / "liveops").mkdir(exist_ok=True)
    print(f"wrote {dst} - fill every TODO, then liveops.py install / gen / check")
    return 0


def cmd_install(game: Path, force: bool) -> int:
    rc = 0
    for src, dst in INSTALL.items():
        s, d = TEMPLATES / src, game / dst
        new = s.read_text(encoding="utf-8")
        if d.exists():
            old = d.read_text(encoding="utf-8").replace("\r\n", "\n")
            if old == new:
                print(f"  same     {dst}")
                continue
            if not force:
                print(f"  CHANGED  {dst} (differs from the template; --force to overwrite)")
                rc = 1
                continue
        write_lf(d, new)
        print(f"  wrote    {dst}")
    return rc


def cmd_mailbox(game: Path, c: dict) -> int:
    fb = c["feedback"]
    x, y, z = fb["position"]
    text = (TEMPLATES / "luau" / "install_mailbox.luau").read_text(encoding="utf-8")
    for k, v in {"NAME": fb["mailbox_name"], "X": x, "Y": y, "Z": z, "YAW": fb.get("yaw", 0),
                 "PROMPT": fb["prompt"], "FOLDER": fb["scenery_folder"]}.items():
        text = text.replace("{{" + k + "}}", str(v))
    out = game / "liveops" / "install_mailbox.luau"
    write_lf(out, text)
    print(f"wrote {out.relative_to(game)} - run it with execute_luau in EDIT mode, then save the place")
    return 0


def report(title: str, errs: list[str]) -> bool:
    print(f"  {'PASS' if not errs else 'FAIL'}  {title}")
    for e in errs:
        print(f"        {e}")
    return not errs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["init", "install", "validate", "gen", "mailbox", "check", "review", "change"])
    ap.add_argument("--dir", default=".")
    ap.add_argument("--check", action="store_true", help="gen: fail instead of writing")
    ap.add_argument("--force", action="store_true", help="install: overwrite changed files")
    ap.add_argument("--release", action="store_true", help="check: also fail on any open policy HOLD")
    ap.add_argument("--dashboard", type=Path, help="review: Creator Dashboard funnel export (.csv or .json)")
    ap.add_argument("--feedback", type=Path, help="review: a feedback raw_*.json (default: the newest)")
    ap.add_argument("--date", default=None, help="review: date for the file name (default today)")
    ap.add_argument("--out", type=Path, help="review: write here instead of liveops/review_<date>.md")
    ap.add_argument("--step", help="change: Funnel.Key the change targets")
    ap.add_argument("--hypothesis", help="change: why players stop there, one sentence")
    ap.add_argument("--edit", help="change: ONE Config edit, 'File.Path old -> new'")
    ap.add_argument("--predict", help="change: the metric and the value it should reach")
    ap.add_argument("--was", type=float, help="change: the conversion %% now (from the review)")
    a = ap.parse_args()
    game = Path(a.dir).expanduser().resolve()

    if a.cmd == "init":
        return cmd_init(game)
    if a.cmd == "install":
        return cmd_install(game, a.force)
    c = load(game)
    if a.cmd == "validate":
        return 0 if report("contract", validate(game, c)) else 1
    if a.cmd == "gen":
        errs = validate(game, c)
        if errs:
            report("contract", errs)
            return 1
        errs = gen(game, c, a.check)
        return 0 if (not a.check or report("generated config", errs)) else 1
    if a.cmd == "mailbox":
        return cmd_mailbox(game, c)
    if a.cmd == "review":
        if not a.dashboard:
            ap.error("review needs --dashboard <export.csv|.json>")
        return review.cmd_review(game, c, funnel_steps, a.dashboard.resolve(), a.feedback, a.date
                                 or time.strftime("%Y-%m-%d"), a.out)
    if a.cmd == "change":
        if not (a.step and a.hypothesis and a.edit and a.predict):
            ap.error("change needs --step, --hypothesis, --edit and --predict")
        return review.cmd_change(game, c, funnel_steps, a.step, a.hypothesis, a.edit, a.predict, a.was)
    # check: every headless gate, cheapest first
    ok = report("contract (liveops.json)", validate(game, c))
    holds: list[str] = []
    if ok:
        ok &= report("generated config up to date", gen(game, c, True))
        ok &= report("wiring (every declared step has a call site)", wiring(game, c))
        ok &= report("stores (no live store reachable from Studio or a test place)", stores_gate(game, c))
        if (game / "liveops" / "changes.md").exists():
            ok &= report("changes log (one edit, one metric, one open at a time)",
                         review.check_changes(game / "liveops" / "changes.md"))
        if isinstance(c.get("shop"), dict):
            holds = shop.validate(game, c, dump_luau_config)[1]
            print("  ----  shop ladder (prices read from the game's config)")
            for line in shop.report_lines(game, c, dump_luau_config):
                print(f"        {line}")
    for h in holds:
        print(f"  HOLD  {h}")
    if holds:
        print(f"        {len(holds)} HOLD(s): the developer's call. check --release fails until each is settled.")
    if a.release and holds:
        ok = False
    print("liveops check" + (" --release" if a.release else "") + ":", "GREEN" if ok else "RED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
