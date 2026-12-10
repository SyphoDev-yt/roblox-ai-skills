"""roblox-liveops stage 6: the tune loop. Used by liveops.py:

    liveops.py review --dir <game> --dashboard <export.csv|.json> [--feedback raw.json] [--date D]
    liveops.py change --dir <game> --step Funnel.Key --hypothesis "..." --edit "..." --predict "..."

Tizzy's loop: qualitative + quantitative data, ONE hypothesis about the biggest
bottleneck, ONE change, measure again. `review` merges three things that already
exist into liveops/review_<date>.md:
  * the Creator Dashboard funnel numbers (an export, see DASHBOARD below),
  * the newest feedback (liveops/feedback/raw_*.json from feedback_report.py:
    every mailbox note carries the onboarding step and each funnel's last step),
  * the pace sim's prediction (liveops/pace_report.json),
and points at the largest drop in the onboarding funnel and in each milestone
funnel, with the feedback written at that step and what the sim says about that
minute. It ends by asking for ONE hypothesis and ONE Config edit; `change` logs
them in liveops/changes.md with the metric they should move. The next `review`
measures that metric and writes the result into the open entry; `change` refuses
a new entry while one is still unmeasured. Nothing here edits the game.

DASHBOARD. Roblox does not document its funnel export format, so two inputs work:
  * JSON in this shape (type the numbers off the Funnel page if there is no export):
      {"exported": "2026-10-20", "window": "last 7 days",
       "funnels": {"Onboarding": [{"step": "Join", "users": 120}, ...],
                   "Wardens": [{"step": "Zone1", "users": 40}, ...]},
       "retention": {"D1": 0.11, "D7": 0.03}, "benchmark_d1": [0.12, 0.19]}
  * CSV: one row per step, with a step column (name or number), a users column
    and, for more than one funnel, a funnel column. Columns are found by name
    ("step", "user"/"player"/"count", "funnel"). Steps match the contract by key,
    by the step name Analytics logged, or by step number.
"""
from __future__ import annotations

import csv
import json
import re
import time
from pathlib import Path

MIN_USERS = 5  # a drop measured on fewer players than this is noise, not a finding
CHANGE_RE = re.compile(r"^## (C\d+) ", re.M)


# ----------------------------------------------------------------------------- inputs

def funnel_defs(game: Path, c: dict, steps_of) -> dict[str, list[dict]]:
    """funnel name -> [{key, name}] from the contract; onboarding is 'Onboarding'."""
    out = {"Onboarding": [{"key": s["key"], "name": s["name"]} for s in c["onboarding"]["steps"]]}
    cache: dict = {}
    for f in c["funnels"]:
        out[f["name"]] = [{"key": s["key"], "name": s["name"]} for s in steps_of(game, f, cache)]
    return out


def _match(defs: list[dict], label: str) -> str | None:
    label = str(label).strip()
    m = re.match(r"^(\d+)\s*[-.:)]?\s*(.*)$", label)
    for d in defs:
        if label in (d["key"], d["name"]) or (m and m.group(2) in (d["key"], d["name"])):
            return d["key"]
    if m and not m.group(2) and 1 <= int(m.group(1)) <= len(defs):
        return defs[int(m.group(1)) - 1]["key"]
    return None


def load_dashboard(path: Path, defs: dict[str, list[dict]]) -> tuple[dict, list[str]]:
    """{'funnels': {name: {key: users}}, 'meta': {...}} and warnings."""
    warns: list[str] = []
    funnels: dict[str, dict[str, int]] = {}
    meta: dict = {}
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        meta = {k: v for k, v in raw.items() if k != "funnels"}
        rows = [(fname, r.get("step"), r.get("users")) for fname, lst in raw.get("funnels", {}).items()
                for r in lst]
    else:
        table = list(csv.DictReader(path.open(encoding="utf-8-sig", newline="")))
        if not table:
            return {"funnels": {}, "meta": {}}, ["dashboard export is empty"]
        cols = list(table[0].keys())
        step_col = next((k for k in cols if "step" in k.lower()), None)
        users_col = next((k for k in cols if any(w in k.lower() for w in ("user", "player", "count"))), None)
        fun_col = next((k for k in cols if "funnel" in k.lower()), None)
        if not step_col or not users_col:
            return {"funnels": {}, "meta": {}}, [f"CSV needs a step column and a users column; found {cols}"]
        rows = [(r.get(fun_col) if fun_col else "Onboarding", r[step_col], r[users_col]) for r in table]
    for fname, label, users in rows:
        fname = "Onboarding" if str(fname).lower() in ("onboarding", "onboarding funnel") else str(fname)
        if fname not in defs:
            warns.append(f"funnel '{fname}' is not in the contract; skipped")
            continue
        key = _match(defs[fname], label)
        if key is None:
            warns.append(f"{fname}: step '{label}' matches no contract step; skipped")
            continue
        try:
            n = int(float(str(users).replace(",", "")))
        except ValueError:
            warns.append(f"{fname}.{key}: users '{users}' is not a number; skipped")
            continue
        funnels.setdefault(fname, {})[key] = n
    return {"funnels": funnels, "meta": meta}, warns


def newest(folder: Path, pattern: str) -> Path | None:
    files = sorted(folder.glob(pattern)) if folder.exists() else []
    return files[-1] if files else None


# ----------------------------------------------------------------------------- analysis

def drops(defs: list[dict], users: dict[str, int]) -> list[dict]:
    """Step-to-step conversion along the contract order, skipping steps with no number."""
    seq = [(d["key"], users[d["key"]]) for d in defs if d["key"] in users]
    out = []
    for (ka, a), (kb, b) in zip(seq, seq[1:]):
        if a <= 0:
            continue
        out.append({"from": ka, "to": kb, "users_from": a, "users_to": b,
                    "conversion": b / a, "lost": a - b})
    return out


def largest(ds: list[dict]) -> dict | None:
    real = [d for d in ds if d["users_from"] >= MIN_USERS]
    return max(real, key=lambda d: (1 - d["conversion"], d["lost"])) if real else None


def notes_at(notes: list[dict], funnel: str, key: str) -> list[dict]:
    """Mailbox notes written by players whose last step in `funnel` was `key`."""
    field = "step" if funnel == "Onboarding" else funnel
    return [n for n in notes if str(n.get(field)) == key]


def sim_rows(pace: dict | None, strategy: str) -> dict[str, dict]:
    if not pace or strategy not in pace.get("strategies", {}):
        return {}
    return {r["id"]: r for r in pace["strategies"][strategy]["rows"]}


def sim_line(rows: dict, mid: str) -> str:
    r = rows.get(mid)
    if not r:
        return f"`{mid}`: not reached by the simulated players inside the horizon"
    return (f"`{mid}`: median {r['median']:.1f} min (p10 {r['p10']:.1f}, p90 {r['p90']:.1f}), "
            f"reached in {r['reached']:.0%} of runs")


# ----------------------------------------------------------------------------- changes.md

def read_changes(path: Path) -> list[dict]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    out = []
    parts = CHANGE_RE.split(text)
    for i in range(1, len(parts), 2):
        body = parts[i + 1]
        f = dict(re.findall(r"^- (\w+): (.*)$", body, re.M))
        out.append({"id": parts[i], **f})
    return out


def check_changes(path: Path) -> list[str]:
    """Every entry has one step, hypothesis, edit, metric/prediction and a result
    line; at most one result is still open."""
    errs = []
    open_ = []
    for ch in read_changes(path):
        for k in ("step", "hypothesis", "edit", "predict", "result"):
            if not ch.get(k, "").strip():
                errs.append(f"liveops/changes.md {ch['id']}: no '{k}' line")
        if ";" in ch.get("edit", "") or " and " in ch.get("edit", ""):
            errs.append(f"liveops/changes.md {ch['id']}: ONE Config edit per change (found a list)")
        if ch.get("result", "").startswith("open"):
            open_.append(ch["id"])
    if len(open_) > 1:
        errs.append(f"liveops/changes.md: {', '.join(open_)} are all unmeasured; measure one before the next")
    return errs


def measure_open(path: Path, funnels: dict, defs: dict, review_name: str) -> str | None:
    """Fill the open change's result from this review's numbers; return a summary."""
    changes = read_changes(path)
    ch = next((x for x in changes if x.get("result", "").startswith("open")), None)
    if not ch:
        return None
    fname, _, key = ch["step"].partition(".")
    users = funnels.get(fname, {})
    seq = [(d["key"], users[d["key"]]) for d in defs.get(fname, []) if d["key"] in users]
    now = None
    for (ka, a), (kb, b) in zip(seq, seq[1:]):
        if kb == key and a > 0:
            now = (ka, kb, b / a)
    if now is None:
        return f"{ch['id']} ({ch['step']}): this export has no number for that step; still open"
    was = re.search(r"was ([\d.]+)%", ch.get("predict", ""))
    res = (f"measured {now[2]:.0%} {now[0]}->{now[1]} in {review_name}"
           + (f" (was {was.group(1)}% when logged)" if was else ""))
    text = path.read_text(encoding="utf-8")
    start = text.index(f"## {ch['id']} ")
    end = text.find("\n## ", start + 1)
    end = len(text) if end < 0 else end
    block = text[start:end].replace("- result: open", f"- result: {res}", 1)
    path.write_text(text[:start] + block + text[end:], encoding="utf-8", newline="\n")
    return f"{ch['id']} ({ch['step']}, edit: {ch['edit']}): {res}. Predicted: {ch['predict']}"


# ----------------------------------------------------------------------------- commands

def cmd_review(game: Path, c: dict, steps_of, dashboard: Path, feedback: Path | None,
               date: str, out: Path | None) -> int:
    defs = funnel_defs(game, c, steps_of)
    dash, warns = load_dashboard(dashboard, defs)
    live = game / "liveops"
    fb_path = feedback or newest(live / "feedback", "raw_*.json")
    notes = json.loads(fb_path.read_text(encoding="utf-8")) if fb_path else []
    pace_path = live / "pace_report.json"
    pace = json.loads(pace_path.read_text(encoding="utf-8")) if pace_path.exists() else None
    gate = c["pacing"]["gate_strategy"]
    rows = sim_rows(pace, gate)
    out = out or live / f"review_{date}.md"
    measured = measure_open(live / "changes.md", dash["funnels"], defs, out.name) if out.parent == live else None

    meta = dash["meta"]
    md = [f"# Review {date}: {c['game']}", "",
          f"Inputs: dashboard `{dashboard.name}`"
          + (f" ({meta.get('window')}, exported {meta.get('exported')})" if meta.get("window") else "")
          + f"; feedback `{fb_path.name if fb_path else 'none'}` ({len(notes)} notes); "
          f"sim `{pace_path.name if pace else 'none'}` (strategy {gate}).", ""]
    if warns:
        md += ["**Input warnings:**", ""] + [f"- {w}" for w in warns] + [""]
    if measured:
        md += ["## The last change", "", f"- {measured}", ""]
    ret = meta.get("retention")
    if ret:
        band = meta.get("benchmark_d1")
        md += ["## Retention", "", " ".join(f"{k} {v:.1%}" for k, v in ret.items())
               + (f" (similar games' D1 band {band[0]:.0%}-{band[1]:.0%}, from the dashboard's Benchmarks)"
                  if band else " (compare with the dashboard's own Benchmarks band, never the video's numbers)"), ""]

    biggest = []
    for fname, d in defs.items():
        users = dash["funnels"].get(fname)
        if not users:
            continue
        ds = drops(d, users)
        big = largest(ds)
        md += [f"## {fname}", "", "| from | to | players | conversion | lost |", "|---|---|---|---|---|"]
        for x in ds:
            star = " **largest**" if big and x is big else ""
            md.append(f"| {x['from']} | {x['to']} | {x['users_from']} -> {x['users_to']} | "
                      f"{x['conversion']:.0%}{star} | {x['lost']} |")
        md.append("")
        if not big:
            md += [f"No step had {MIN_USERS}+ players: not enough data for a finding.", ""]
            continue
        biggest.append((fname, big))
        at = notes_at(notes, fname, big["from"])
        md += [f"**Largest drop:** {big['from']} -> {big['to']}: {1 - big['conversion']:.0%} of "
               f"{big['users_from']} players never reached {big['to']}.", "",
               f"**Feedback written at {big['from']}** ({len(at)} notes):", ""]
        md += [f"- {n.get('text', '').strip()} _(minute {n.get('minute', '?')}, "
               f"{', '.join(n.get('themes', [])) or 'no theme'})_" for n in at[:15]] or ["- none"]
        themes: dict[str, int] = {}
        for n in at:
            for th in n.get("themes", []):
                themes[th] = themes.get(th, 0) + 1
        if themes:
            md += ["", "Themes there: " + ", ".join(f"{k} {v}" for k, v in sorted(themes.items(), key=lambda kv: -kv[1]))]
        mid_a, mid_b = f"{fname}.{big['from']}", f"{fname}.{big['to']}"
        md += ["", "**What the pace sim predicted there:**", "", f"- {sim_line(rows, mid_a)}",
               f"- {sim_line(rows, mid_b)}"]
        if pace:
            flagged = [p for p in pace["strategies"].get(gate, {}).get("problems", [])
                       if mid_b in p or mid_a in p]
            md += [f"- sim gate said: {p}" for p in flagged] or ["- the sim gate flagged nothing here"]
        md.append("")

    md += ["## Decision (the developer's call)", "",
           "Pick ONE bottleneck from the drops above. Write:", "",
           "- **Hypothesis:** why players stop there, in one sentence, citing the notes or the sim.",
           "- **One Config edit:** a single value, `File.Path old -> new`. Re-run `pace_sim.py` "
           "(and `--with-purchases`) on it before it ships; test place first, then live.",
           "- **Metric:** the conversion it should move, and to what.", "",
           "Then log it (this refuses while an earlier change is unmeasured):", "", "```bash"]
    if biggest:
        f, b = biggest[0]
        md.append(f'python ~/.claude/skills/roblox-liveops/scripts/liveops.py change --dir . --step {f}.{b["to"]} '
                  f'--was {100 * b["conversion"]:.0f} --hypothesis "..." --edit "File.Path old -> new" '
                  f'--predict "{b["from"]}->{b["to"]} from {100 * b["conversion"]:.0f}% to ..%"')
    md += ["```", "", f"_Generated {time.strftime('%Y-%m-%d %H:%M')} by liveops.py review. The numbers "
           "are the dashboard's; the hypothesis is a person's._"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out}")
    for w in warns:
        print(f"  warn  {w}")
    for f, b in biggest:
        print(f"  {f}: largest drop {b['from']} -> {b['to']} ({b['conversion']:.0%} convert, {b['lost']} lost)")
    if measured:
        print(f"  last change: {measured}")
    return 0


def cmd_change(game: Path, c: dict, steps_of, step: str, hypothesis: str, edit: str, predict: str,
               was: float | None) -> int:
    path = game / "liveops" / "changes.md"
    defs = funnel_defs(game, c, steps_of)
    fname, _, key = step.partition(".")
    if fname not in defs or key not in [d["key"] for d in defs[fname]]:
        print(f"--step '{step}' is not Funnel.Key from the contract (e.g. Onboarding.FirstWildWin)")
        return 1
    if ";" in edit or " and " in edit:
        print("--edit takes ONE Config edit. Pick one; the next review measures it.")
        return 1
    if not re.search(r"->", edit):
        print("--edit must read 'File.Path old -> new'")
        return 1
    changes = read_changes(path)
    open_ = [x["id"] for x in changes if x.get("result", "").startswith("open")]
    if open_:
        print(f"{open_[0]} has no measured result yet: run liveops.py review on the next export first.")
        return 1
    n = len(changes) + 1
    if was is not None and "was " not in predict:
        predict = f"{predict} (was {was:g}%)"
    head = "" if path.exists() else (
        "# Changes\n\nOne hypothesis, one Config edit, one metric per entry (roblox-liveops stage 6). "
        "`liveops.py review` fills each result from the next dashboard export.\n\n")
    entry = (f"## C{n} {time.strftime('%Y-%m-%d')}\n\n- step: {step}\n- hypothesis: {hypothesis}\n"
             f"- edit: {edit}\n- predict: {predict}\n- result: open\n\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(head + entry)
    print(f"logged C{n} in liveops/changes.md. Re-run pace_sim.py on the edit, test place first, then live.")
    return 0
