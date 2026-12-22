---
name: roblox-build-orchestrator
description: Runs a Roblox game build pipeline as a timed, logged run (market research, design, code, map/3D/UI/animation/VFX/SFX, assembly, playtest, publish), fans the asset block out to subagents by default and checks from measured data whether the split paid off, enforces the write boundary so only one thread ever touches Studio, and keeps a timestamped ledger of stalls, fallbacks and interventions with a debts gate so a run cannot end with known defects. Use this whenever you are running or planning a full Roblox build or a practice run, want the agent pipeline orchestrated, parallelised, or handed to a manager agent, mention an intervention counter, the 30-minute stall rule, or Tier 2 to Tier 1 fallbacks, or ask whether subagents would help a Roblox build. Also use it to rehearse the roster on a practice run before a build you care about, because an untested orchestration layer is a second variable.
---

# Roblox Build Orchestrator

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

Runs a Roblox game build end to end under a wall-clock cap, with a ledger that
doubles as the evidence of how the run went. The pipeline itself (stages, specs,
gates) is defined by the `create-roblox-game` skill; this skill times it, logs it,
and splits the asset block across workers. It orchestrates the stage skills
(`roblox-3d-model`, `roblox-texture-gen`, `roblox-ui`, `roblox-animation`,
`roblox-vfx`, `roblox-sfx`, `roblox-map`); it does not replace them.

## Start here

If you invoke this skill, walk the user through the below and run the commands
for them. Nobody should have to remember any of it.

**Setup.** The worker definitions ship in this skill's `agents/` folder and must
be installed where Claude Code reads agents (`~/.claude/agents/`). The pack's
installer normally does this. Once installed, **the installed copy is the one you
keep up to date**; this folder is the copy to reinstall from. After a machine
change, install only the workers that are missing:

```bash
mkdir -p ~/.claude/agents && cp -n ~/.claude/skills/roblox-build-orchestrator/agents/*.md ~/.claude/agents/
```

`cp -n` never overwrites an existing file, so a worker you have edited is kept.

**Every run, three steps:**

1. **Start the ledger.** `run_log.py init --run <name>` (mode defaults to `fanout`)
2. **Run the pipeline**: the spine on this thread, the asset block fanned out to
   the workers, bracketing each stage and logging every event as it happens.
   Details under *Mode B* below.
3. **Check the split.** `run_log.py decide`, then `run_log.py debts`.

Fan-out is the default, for the reason in the next section. `decide` does not
choose whether to fan out; it reports whether the split paid off on the clock, so
the stage boundaries and briefs can be retuned.

## The rule that decides the architecture

**Fan out the asset block by default. The spine stays on one thread.**

An earlier rule said "solo is the default, fan-out has to be earned by a
measurement". That rule was measured against wall-clock, which turned out to be
the wrong meter. A solo run of the whole pipeline fit its clock and still cost far
more than it needed to, for two reasons: every tool call re-sends the whole
conversation, so cost grows closer to quadratic than linear over a long window
(images are the worst case, and in a worker they stay in the worker); and
per-agent model tiers only apply inside a subagent. `create-roblox-game` SKILL.md,
*Running it*, has the full account. `--mode solo` still exists for a run that
deliberately avoids workers.

The original reasoning still limits WHAT fans out, so it is kept below. The best
controlled evidence on multi-agent systems (Nature Machine Intelligence 2026, 260
configurations with compute held constant) found that single-agent baseline
performance is the strongest predictor of whether coordination helps, and that
past a capability threshold extra agents make things *worse*. Anthropic's own
multi-agent win is explained almost entirely by token spend, not by coordination.

Two consequences:

- Only independent, generation-heavy stages fan out (the asset block). The
  dependency-heavy spine never does.
- An untested orchestration layer is a second variable. If a run goes badly you
  cannot tell whether the model failed at making a game or the briefing failed at
  handing out work. Rehearse any roster change on a practice run first.

## Every run, regardless of mode: the ledger

A number reconstructed afterwards from memory is not evidence, and the 30-minute
stall rule is the rule most likely to be broken in the moment, so it needs
something outside the moment to enforce it.

Start every run, including a practice run, with:

```bash
python ~/.claude/skills/roblox-build-orchestrator/scripts/run_log.py init --run <name>
```

`--mode` defaults to `fanout`; pass `--mode solo` only for a run that spawns no
workers. `--plan` defaults to the built-in stage budgets; pass a JSON file
(a list of `{"stage", "budget_min", "parallelisable"}` rows, which REPLACES the
default whole) when a game's design adds stages such as `cutscene`, so they get a
budget instead of a "not in the plan" warning. The built-in plan's stage names
match what `create-roblox-game`'s `section.py` brackets: market-research,
design-spec, code, map, 3d-meshes, ui, animation, vfx, sfx, assembly-playtest,
publish.

Then bracket each stage and log every event as it happens, not afterwards:

```bash
run_log.py start --stage 3d-meshes
run_log.py event --kind fallback --stage 3d-meshes --note "TRELLIS.2 queue 8m, dropped to Cube 3D"
run_log.py end   --stage 3d-meshes --status fell-back
run_log.py status                 # is the current stage past the stall rule
run_log.py counter                # one status line; also written to counter.txt
run_log.py report                 # stage timing table + event lists
run_log.py decide                 # did the fan-out split pay off, from what was measured
```

`counter.txt` is a single line that anything can tail (a text overlay, a status
bar, a dashboard), so a live count stays honest without anyone maintaining it by
hand.

Approval stops between sections are optional. A build can run every stage end to
end on the go-ahead, asking only about real blockers and the storyboard approvals that
VFX and cutscenes need, or stop after each section
for people who want to check the work first. The ledger, the stall rule and the
debts gate apply to both.

### What counts as an intervention

Log the ones that count with `--kind intervention` the moment they happen.

**Free, does not count:** pressing Play, stopping a test, clicking Publish;
restarting a crashed or stuck MCP server; approving a tool call; creating the
universe and place shell once before the run; anything purely mechanical that no
API can reach.

**Counts:** writing or editing any line of code yourself; making a design or art
decision; choosing which sound or animation to use (but the agent searching and
selecting from the Creator Store itself is **not** an intervention); telling it
*what* is wrong rather than *that* something is wrong; choosing between options
it presents; clicking through a third-party plugin GUI on the agent's behalf.

A stall the agent resolves itself is not an intervention. Log it as
`--kind stall` so the report still shows where the time went.

## Mode A: solo (only when deliberately avoiding workers)

One thread runs the whole pipeline in order, calling the existing skills per
stage: `roblox-3d-model`, `roblox-texture-gen`, `roblox-ui`, `roblox-animation`,
`roblox-vfx`, `roblox-map`.

Two mechanical rules make the cap real, in this mode and in Mode B alike:

- **Stall rule.** If one problem eats 30 minutes, stop working on it, take the
  pre-authorised fallback so the run keeps moving, and log it. Check with
  `run_log.py status` at each stage boundary.

  **It protects the RUN, not the FIX, and those are different things.** The
  fallback is what stops one problem eating the run. It is not permission to
  ship the defect. Every stalled problem is healed before the run is called
  done - always, on every run, with no exception and no mode in which it is
  acceptable to carry it forward.

  Measured in one run: the mesh stage stalled, fell back, and the build shipped
  with Cylinder coins - an incomplete game. The cause was a missing `import os`
  in a vendored repo. One hour, once, and every run afterwards has real meshes.
  Deferring that fix does not save time, it re-spends it on every future run and
  ships a worse game each time.

  **The premise is one prompt equals a full game.** That is incompatible with a
  pipeline carrying defects it has already diagnosed. So a run is not finished
  when the game is built - it is finished when `run_log.py debts` exits clean.
  It gates by default; `--list` prints without gating and is for reading
  mid-run, not for finishing one.

- **Fallbacks are pre-authorised.** On animation, attempt Tier 2 first, then fall back to
  Tier 1 without asking. Sound has one route, the Creator Store by asset id
  (`roblox-sfx`), unless the user asks for sounds made for the game. An agent stopping to
  ask permission to fall back is an intervention caused by an incomplete brief, which is a
  self-inflicted tick on the counter.

At the end, run `run_log.py decide`. In a solo run it reports the same numbers
and reminds you that fan-out is the default.

## Mode B: fan-out (the default)

Fan out **the asset block only**: map, 3D meshes (with their colour and
materials), UI, animation, VFX, SFX. Those six are mutually independent, all
downstream of the one design spec, all generation-heavy, and each already produces
a file. That is the shape fan-out is for.

Market research does not fan out by default: `roblox-market-research`'s scans
must run one at a time, and reading each row is judgment, so `create-roblox-game`
runs it on the main thread. `roblox-market-scout` stays installed for a brief
that explicitly wants independent genre candidates researched in parallel (each
scout still runs its own scans one at a time).

**Do not fan out the spine.** Design needs research, code needs design, assembly
needs code and assets, playtest needs assembly. Anthropic names dependency-heavy
work as the poor-fit case explicitly, and adds that coding tasks have fewer
genuinely parallel parts than research does.

### The write boundary is the hard constraint

The Roblox DataModel is single shared mutable state. Two agents doing
`execute_luau` concurrently is the conflicting-writes failure in its purest form,
and it is a failure shape that has already happened twice in practice: the
duplicate-server timeout deadlock in an old third-party `robloxstudio-mcp` server
(use the official built-in Studio MCP), and the Rojo double-connection duplicates
that killed every Knit controller. Exactly one Studio connection is the rule.

So:

- **Workers write files to disk and nothing else in Studio.** Map builds, meshes,
  `.model.json`, KeyframeSequence specs, VFX kits, SFX candidate lists and probe
  scripts, manifests. No Studio tools at all (`disallowedTools` names the Studio
  MCP). Open Cloud uploads are network calls, not DataModel writes, so the mesh
  (Model + Image), UI (icons) and anim (animations, after `dump.luau`) workers may
  upload and record the ids in their manifests. Map, VFX and SFX workers do not
  upload.
- **One thread does every `execute_luau`, `insert_asset`, installer script,
  assembly, and publish.**

This costs nothing to adopt because the existing skills already emit files rather
than mutating Studio directly. It is enforced by the tool allowlist in each
worker definition, not by asking politely, because a prompt does not reliably hold
a boundary and an allowlist does. If your Studio MCP server has a different name
from `Roblox_Studio`, change the `disallowedTools` line in each installed worker
to match (see `LOCAL.md`).

### The roster

Installed at `~/.claude/agents/` (see *Start here*); the installed files are the
ones that set tools and limits. Works identically in the Claude Code terminal and
the desktop app, since both read the same directory.

**Pass `model` explicitly on every Agent call** with the model the user wants for
workers; the frontmatter below is only a default. **Cap heavy fan-outs at about
five agents**: the usage window is shared, so 13 parallel agents burned it in 1.5
hours and all died together. Keep all state on disk, give each agent its own
scratch subfolder, resume a stopped agent with SendMessage rather than a fresh
spawn, and when one dies, compare what it wrote to disk with the place before
reporting.

| Worker | Model | Writes | Tools |
|---|---|---|---|
| `roblox-asset-map` | opus | `work/map/` build + prover report | file ops, Bash, WebFetch, no Studio |
| `roblox-asset-mesh` | opus | meshes, uploaded Model + Image ids, `install.luau`, measured manifest | file ops, Bash, WebFetch, no Studio |
| `roblox-asset-ui` | opus | `.model.json` + Luau + PNG mockup per page, uploaded icons + bank | file ops, Bash, no Studio |
| `roblox-asset-anim` | opus | FK specs, renders, `build.lua`, `dump.luau`, uploaded ids | file ops, Bash, no Studio |
| `roblox-asset-vfx` | opus | Studio kits + VFX manifest | file ops, Bash, no Studio |
| `roblox-asset-sfx` | haiku | candidate ids, probe scripts, `handoff.json` (no audio files) | file ops, Bash, web, no Studio |
| `roblox-market-scout` | sonnet | one findings file per genre (+ its scans) | read + web, Bash for the market scripts only, no writes to the build |

The tiering rule (from `create-roblox-game`): **if a human will LOOK AT what the
worker produces, the worker has to be able to judge it**, so everything visual runs
on opus. Gates catch categorical failures, not quality, and the saving comes from
images staying inside the worker, so a worker that cannot judge its own render has
to ship it to the parent, which re-imports the cost the split was buying. Sound
stays cheap because nothing in this pipeline can hear; market research stays
cheaper because it gathers and cites.

Each is read-only with respect to Studio by construction. `maxTurns` caps the number of
turns, not minutes: one Blender render can take many minutes inside a single turn, so the
wall-clock stop goes in the brief (*Briefing a worker*).

## Briefing a worker

Workers start cold. They see none of this conversation. An underspecified brief is
the top cause of duplicated work and skipped verification, and every resulting
stall is a tick on the counter.

Every brief carries four fields. The stop condition is the one most often left off
and the one that matters most on a clock.

```
OBJECTIVE   One self-contained outcome. Not a share of a goal you can see and it cannot.
OUTPUT      Exact files, exact paths, exact manifest shape. So the result merges without re-reading.
TOOLS       Which skill to use, which sources, which tier to attempt first.
BOUNDARIES  What is out of scope, the fallbacks the worker may take itself (pre-authorised),
            whether it may upload, and the wall-clock stop. A Studio-side fallback
            (generate_mesh, search_asset) is the assembly thread's, never the worker's.
            Report partial work rather than overrunning.
```

Worked examples for every worker, with the exact manifest shapes the assembly
thread expects, are in `references/stage-briefs.md`. Read that before the first
fan-out run rather than improvising briefs on the day.

**Brief to the newest standards, not the newest brief.** The worker files,
`stage-briefs.md` and even the asset skills can predate the user's latest
corrections. Before launching, compare each brief's and skill's date against the
user's newest related feedback, write the newer rules into one standards file for
the run, and start every brief with "read the current SKILL.md and the standards
file; the standards file wins over older briefs". Any brief that may render in
Blender says "Cycles CPU only, one Blender at a time": a GPU render beside Studio
has killed Studio.

## What the manager keeps

Never delegated, for the same reason the writes are not:

- The design spec and every design or art decision.
- Verification of every worker report against the artifact it points at. A worker
  saying a mesh is under budget is a claim, not a fact.
- Wiring. A worker's manifest proves its stage finished, never that the game uses
  it: in one run sound, VFX and animation were all complete, gated, green and
  called by nothing. At fan-in, grep the shipping tree for every manifest asset's
  name or id and run `create-roblox-game/scripts/verify_wired.py` in both passes;
  an asset nothing references is an open defect. A worker that swapped in a
  cheaper artifact logs it as a ledger debt, never as a code comment justifying
  it, and the claim that closed off the better path gets tested.
- All Studio interaction, assembly, playtest, and publish.
- The ledger.

When two workers disagree, check the artifact rather than averaging the reports.

## Ending a run

```bash
run_log.py report      # the stage table and the full event history
run_log.py decide      # did the fan-out split pay off, from what was measured
run_log.py debts       # GATES. The run is not finished until this is clean.
```

**`debts` gates by default and is the step that stops a run being a diary.**
It exits non-zero while any debt is open or closed at doc level only, so a run
cannot quietly end unhealed. Measured: a ledger recorded seven fallbacks and two
stalls faithfully and in real time, and then nothing turned a single one into a
fix. They were fixed hours later because a human asked why they had not been
fixed - not because anything surfaced them.

That is a predictable failure of every honest log: **recording an issue feels
like handling it.** The stall rule deliberately says MOVE ON, which is correct
during a timed run and wrong forever. The debt is real and it comes due on the
next run, unfixed.

So after `debts`, work the list, and pick the STRONGEST fix each one allows:

| | Fix | Property |
|---|---|---|
| 1 | **code fix** | the defect becomes unrepresentable. Cannot regress |
| 2 | **gate** | it can still happen, but fails loudly and early |
| 3 | **doc / note** | a future session is told, if it reads it |

**A gate is only real once it has FAILED on a known-bad input.** An untested gate
is a comfort, not a check. And anything left at 3 that could have been 1 or 2
will happen again.

Then write the outcome into your own project notes (a notes or memory skill,
if you use one). The stage timings are the input to retuning the next run's stage
boundaries and briefs, so they are worth keeping even when the run went fine.

If the roster or the briefs changed, rehearse them on a practice run before a
build that matters. Debuting an untested roster is the failure mode this whole
skill exists to avoid.

## Files in this skill

- `scripts/run_log.py` - the ledger, counter, stall check, timing report, fan-out
  check and debts gate. Run `--help` for the full CLI.
- `agents/*.md` - the worker definitions, for installing with `cp -n` (see
  *Start here*).
- `references/stage-briefs.md` - worked briefs and manifest shapes per stage.
- `references/write-boundary.md` - why the single-writer rule exists, with the
  failures that motivated it.
- `LOCAL.template.md` - the machine-specific settings (copy to `LOCAL.md`).
