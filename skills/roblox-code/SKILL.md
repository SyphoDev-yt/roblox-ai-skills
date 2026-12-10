---
name: roblox-code
description: Write the Luau for a Roblox game the way it survives contact with a real playtest - server-authoritative, Knit services and controllers, plain RemoteEvents, every tunable in Config, every rule that can be pure written as a pure Core module with a headless spec - and PROVE it on disk before Studio ever sees it, through gates that need no Studio at all (rojo build, lune run test, luau-lsp type check for unknown globals, bad requires and deprecated APIs, selene, stylua). Scaffolds a complete project that is green on every gate before a line of game code exists. Use whenever the user wants Roblox game code written, a game project set up, Rojo/Wally/Knit wired up, gameplay systems or services built, code reviewed for exploitability or replication bugs, or asks why their remote fires but nothing happens, why a script edit had no effect, why duplicate modules appeared, or why the character fights their own movement code. Also for DataStore saves and session locks, simulator economy curves and rebirths, physics and network ownership, and lag or performance.
---

# Roblox code that can be proven without Studio

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

The hard constraint on this platform is not the language, it is **feedback**. A
running Roblox game is slow and partial to inspect from outside. Studio's built-in
MCP can read it: `execute_luau` with `datamodel_type: "Server"` or `"Client"` sees
the running game's instances, attributes, HUD text and LogService, and
`screen_capture` and the input tools work in Play (measured 2026-10-07). But every
round trip takes seconds, a call over about 30 s times out, and the game's *module
state* is out of reach: its `require` returns a separate copy, so Knit reports
"not started". The cheapest complete channel is still what the game prints to
`LogService`. (The older "play mode cannot be inspected at all" was true of the
third-party MCP server, retired 2026-09-28.)

Everything below follows from that. Because the running game is expensive and
partial to watch, **as much of it as possible must be decidable while it sits still.**

```
write code on disk
  -> rojo build      does it parse and assemble?         ~1s
  -> lune run test    does the pure logic still hold?     no engine, no Studio
  -> luau-lsp analyze  certain bugs: unknown global, bad require, deprecated API
  -> selene           lint
  -> stylua --check   format
  -> rojo serve       Studio sees it     <- the FIRST time Studio is involved
  -> playtest         a human, plus LogService
```

The gates before Studio. `scripts/check.py` runs them (plus two no-tool checks and
the luau-lsp type gate) and stops at the first build failure, because a project that will not build makes every later message
noise rather than signal.

---

## The five standing rules

These came out of a v1 post-mortem on a real game that had to be rebuilt. They
are not style preferences.

**1. Disk is the only source of truth.** Studio connects via `rojo serve`. Never
edit a script inside Studio, and never write a `Source` over MCP that is not a
copy of the file on disk. MCP is for geometry, inspection and screenshots, plus
one exception: when Rojo cannot connect, push the disk file's text into the open
place with `execute_luau` (only the scripts whose `Source` differs) rather than
rebuilding and reopening Studio. (v1
died of Studio-to-disk drift.)

**2. Pure logic lives in `src/shared/Core/`, Instances live at the edges.** If a
function can be written without touching an Instance, it must be. That is the
only reason any of this is testable at all.

**3. Gameplay and cross-client paths go through one `Net.luau`** of plain
RemoteEvents, every name declared in one place. Knit is lifecycle and DI
scaffolding, not transport. When you cannot watch the game run, the most
primitive debuggable transport wins.

**4. Cosmetics can never break gameplay.** Effects resolve async, fail inert,
every one pcall-isolated. (v1's grapple was killed by a tracer.)

**5. Every tunable lives in `src/shared/Config/`.** A balance pass must be a data
edit, never a code edit.

---

## Server authority

> The server owns the game. Clients own the display.

| Responsibility | Lives on |
|---|---|
| Game state: health, inventory, score, ownership | **Server** |
| Game logic: damage, purchases, spawning, scoring | **Server** |
| Validation and anti-cheat | **Server** |
| Input, camera, local UI, visual feedback | Client |

Every value that arrives from a client is a **request**. Validate type, then
range, then ownership, before it changes anything:

```lua
remote.OnServerEvent:Connect(function(player: Player, target: unknown)
	if typeof(target) ~= "Vector3" then return end
	local char = player.Character
	if not char or not char.PrimaryPart then return end
	if (target - char.PrimaryPart.Position).Magnitude > MAX_REACH then return end
	-- only now is it a fact
end)
```

The exception worth naming: movement in a fast first-person game is usually
client-authoritative because server-authoritative movement feels awful. That is
a deliberate, documented trade, not an oversight - but it means the *consequences*
of movement (scoring, elimination, rewards) must stay on the server.

---

## Start a project

```bash
python ~/.claude/skills/roblox-code/scripts/new_project.py "Coin Dash" \
    --dir ~/Projects/CoinDash
cd ~/Projects/CoinDash
aftman install && wally install
python ~/.claude/skills/roblox-code/scripts/check.py
```

That last command must print **all gates green** before any game code is written.
Verified on a clean scaffold: rojo build, 3 tests, selene and stylua all pass.
A scaffold that cannot clear its own gates hides the first real failure behind
noise, so step 0 of every build order is "the gates are green with nothing in
the game yet".

Rojo 7.4.1 fails against the current Studio plugin on Content values
("unexpected Content value rbxassetid://..."); pin `rojo-rbx/rojo@7.6.1` in
`aftman.toml` until the scaffold's pin is raised.

What the scaffold gives you: pinned toolchain (rojo 7.4.1, wally 0.3.2, selene
0.28.0, stylua 0.20.0, lune 0.8.9, luau-lsp 1.70.1), Knit + Promise + Signal + Trove, the boot
pair, `Net.luau`, `GameConfig`, one worked Core module with its spec, the
headless runner, and a build stamp in both boot scripts.

---

## Check it

```bash
python ~/.claude/skills/roblox-code/scripts/check.py            # all gates
python ~/.claude/skills/roblox-code/scripts/check.py --fix      # let stylua rewrite
python ~/.claude/skills/roblox-code/scripts/check.py --skip-lint  # build + tests only
```

`rojo build` is the single highest-value command in Roblox development and it is
under-used: it parses every file and assembles the whole tree in about a second,
so it catches a syntax error, a bad `$path`, a file Rojo will not accept, and a
malformed instance file, all without Studio open.

---

## Writing a Core module and its spec

This is the shape that makes the gates worth having. Rules go in, Instances stay
out, and the spec pins the *intent*, not the implementation:

```lua
-- src/shared/Core/Flock.luau
-- Positions come in as flat x/z scalars, NOT Vector3. See the rule below.
function Flock.strays(xs: { number }, zs: { number }, cx: number, cz: number, radius: number): { number }
```

```lua
-- tests/Flock.spec.luau
local Flock = require("../src/shared/Core/Flock")

return {
	["a sheep exactly on the radius is not a stray"] = function()
		-- The boundary is the whole question: off by one here means the wolf
		-- takes a sheep the player was told was safe.
		assert(#Flock.strays({ 10 }, { 0 }, 0, 0, 10) == 0)
	end,
}
```

**Core modules take plain numbers, not Roblox datatypes.** Measured: `Vector3`
and `CFrame` are not globals in Lune, so a Core module that uses them cannot be
required by a spec at all. `require("@lune/roblox")` does provide them, but
importing it into the module under test defeats the point of Core being pure.
Pass `(x, y, z)` scalars across the boundary and build the `Vector3` at the edge,
in the Service or Controller. Every Core module on the reference project follows
this and it is the reason the suite runs at all.

A spec that restates the implementation is worth nothing. A spec that pins the
boundary a designer argued about is worth the whole suite.

More patterns, including the Knit service and controller shapes and the Net
transport: `references/patterns.md`.

---

## The traps that cost real days

Full detail with symptoms in `references/traps.md`. The short list, because
knowing these exist is most of the value:

**A remote payload has THREE ends.** Sender, server relay, receiver. Change the
arguments at one and the untouched middle silently drops every packet - no error
anywhere. Grep the arity across all three before believing a fix.

**Two Rojo connections duplicate every new file.** Two plugin connections create
each new ModuleScript twice, `Knit.AddControllers` then throws on the duplicate
name, and every controller dies at once. One server, one connect.

**ROJO OWNS ITS SUBTREE. A RUNTIME CHILD OF ONE IS DELETED ON THE NEXT CONNECT.**
Anything that must survive a sync has to live in the SOURCE Rojo serves - not in
code that creates it at runtime. This is not intermittent; it is what
reconciliation *is*. Measured 2026-09-09: a service dressed the map at runtime,
replacing 897 prop boxes with MeshParts. It worked - correct kinds, correct
placement, the map finally looked like a map. Then Rojo reconnected and every
tree vanished, because `Workspace.Map` is sourced from a file, and 897 instances
that are in the game and in no source file are, correctly, stale instances to
remove. It reads exactly like "Rojo is broken" and it is the opposite.

The trap underneath it: **`MeshId` is not settable from a Rojo `.model.json`
property table**, which is what pushes people to a runtime step in the first
place. The way out is not runtime - it is `.rbxmx`, Roblox's own XML model
format, where `MeshId` and `TextureID` are ordinary `<Content>` properties:

```xml
<Item class="MeshPart" referent="RBX1"><Properties>
  <Vector3 name="InitialSize"><X>5</X><Y>8.2</Y><Z>5</Z></Vector3>
  <Vector3 name="size"><X>10</X><Y>16.4</Y><Z>10</Z></Vector3>
  <Content name="MeshId"><url>rbxassetid://YOUR_MESH_ID</url></Content>
  <Content name="TextureID"><url>rbxassetid://YOUR_IMAGE_ID</url></Content>
</Properties></Item>
```

`InitialSize` is the mesh's NATURAL size and is what Roblox scales `size`
against; omit it and the mesh is stretched by whatever the importer guessed.
And **edit an rbxmx with an XML parser, never a regex** - a part carrying a
PointLight has a nested `<Item>`, so a flat scan produces unbalanced XML.
`rojo build` catches that, and is the reason to run it after any file rewrite.

**Rojo silently drops a `Position` property.** It does not serialize, so a generated
`.model.json` that places parts with it stacks the whole map at the origin, with every gate
and a live play green (2026-10-31). Use `CFrame`. `check.py` now fails on it
(`check_placement.py`). The only other detector is a screenshot.

**One bad item must not stop a service tick.** A bare `while true` loop dies on its first
error, and a guarded one still aborts everything after the bad item, every tick. A dummy that
lost a limb left 18 of 23 stuck on the ground for the rest of a session. Guard the loop and
audit each item.

**`ScaleTo` is a `Model` method, not a `MeshPart` one.** A MeshPart scales by
setting `.Size`. `clone:ScaleTo(n)` on a MeshPart throws on the first one it
touches - and no static check sees it, because it is a runtime member lookup.

**An established TCP connection is not a synced session.** An unaccepted "Would
you like to connect?" prompt blocked syncing for an entire session while
everything looked connected. That is what the build stamp in the boot scripts is
for: if that exact line is not in Output, Studio is not running your code and no
edit you make can possibly matter.

**A Knit method named the same as its cache field returns the function.** Silent,
type-checks fine, and the value you get back is a function rather than data.

**A bare `pcall` hides the throw.** Always capture and warn the error, or the
failure becomes invisible and you debug the wrong layer for an hour.

**A grounded Humanoid brakes scripted velocity to a stop.** Setting WalkSpeed to
0 is itself a brake, and `ChangeState(Freefall)` loses to the 240Hz state
machine. `SetStateEnabled(Running, false)` with a guaranteed restore is the only
thing that holds.

**`execute_luau` drops all output if the script yields.** Split it into two
calls, or schedule with `task.delay` and return immediately.

**A verifier that cannot find its target must FAIL, not pass.** A check scoped to
the wrong name reported green while 361 defects shipped underneath it. "Not
found" is a failure result.

**Silent runtime traps, each green on every gate** (full detail in `traps.md`):
create every remote at server start and never wire input after a network wait; a
remote fired before any listener goes to the FIRST handler only, so replay State
from one module; Knit runs every `KnitStart` at once, so a yielding controller
needs a `Ready()` and a lookup must never cache a miss; a weak table keyed by
Instances loses live entries; a ragdoll steered by writing every limb's velocity
goes rigid (steer the core); and an `execute_luau` loop whose replacement contains
its search text freezes Studio for good. Never bind an action to right click: it
turns the camera (`references/input.md`).

---

## Anti-patterns

| Anti-pattern | Why it bites | Instead |
|---|---|---|
| `wait()`, `spawn()`, `delay()` | Deprecated scheduler, imprecise | `task.wait/spawn/delay/defer` |
| A number hardcoded in a Service | Balance passes become code changes | `src/shared/Config/` |
| Remote names as bare strings | Typos fail silently | Declared in `Net.luau` |
| Knit auto-remotes for gameplay | Undebuggable when play mode is opaque | `Net.luau` |
| Client-stored state | Exploitable by definition | Server |
| `require` inside a loop | Repeated resolution | Cache the reference |
| Deep `require` chains | Circular dependency hell | Knit's service locator |
| Unbounded `RunService.Heartbeat` work | Frame cost scales with players | Budget it, or use tags |

---

## Reference files

Read the one that matches the job before writing that code. Each follows the rules above; where
its source disagreed, it says so and this skill wins.

- `references/patterns.md` - layout, Knit service and controller shapes, `Net`, Core + spec, Trove.
- `references/traps.md` - the silent failures in full, with symptoms.
- `references/datastores.md` - any save/load code, or when saves load twice, lose data, duplicate
  after a teleport, or throttle: session locking, `UpdateAsync`, `BindToClose`, retry, budgets,
  ordered-store leaderboards.
- `references/simulator-economy.md` - upgrade prices, income per second, rebirths, offline pay,
  big-number display, paid egg odds. Ships `snippets/EconomyMath.luau` + its spec.
- `references/physics-and-ownership.md` - anything unanchored, hit detection, collision groups,
  BodyMover migration, and who owns an assembly (and what an exploiter can do with it).
- `references/roblox-official-skills.md` - which Roblox `rbx-*` skill to load when, and the limits.
- `references/performance.md` - lag, stutter, memory growth, "optimise this": measure-first
  triage, MicroProfiler, Script Profiler, Developer Console, StreamingEnabled, pooling, network.

Gameplay systems (added 2026-12-02; each ships snippets proven green in a fresh scaffold, none yet
played in a live server, so the play matrix still decides):

- `references/npc-ai.md` - NPCs, enemies, pets, and BOTS that stand in for players (rule: a
  game that needs other people fills with bots): FSM vs utility, pathfinding (8 s MoveTo timeout,
  Blocked, stuck), server ownership, think budget by distance, crowd rigs, perception with
  hysteresis. Ships `NpcBrain.luau` + spec, `NpcConfig.luau`, `NpcService.luau`.
- `references/purchases.md` - developer products and game passes: ProcessReceipt that grants
  exactly once (PurchaseId saved under the session lock before PurchaseGranted). Ships
  `ReceiptLedger.luau` + spec and `Purchases.server.luau`. Then run Roblox's
  `rbx-process-receipt-misuse` over it.
- `references/text-filtering.md` - ANY player-written text another player sees (pet names, signs,
  nametags): fail-closed filtering, TextChatService rules. Unfiltered text gets a game removed.
  Ships `TextFilter.luau`.
- `references/teleport.md` - lobby to round server (`TeleportOptions.ReservedServerId`;
  `ReserveServer` is deprecated), parties, untrusted teleport data, capped retries, MemoryStore
  matchmaking. Ships `Matchmaking.luau` + spec and `MatchService.luau`.
- `references/game-feel.md` - hit-stop, shake, FOV punch, flash and knockback in GAMEPLAY, with
  the player's shake/flash settings honoured. Ships `Juice` + `JuiceMath` (+ spec) + `FeelConfig`.
- `references/combat-timing.md` - a move's anticipation / active / recovery / cancel windows as
  data; the server validates hits against the active window. Ships `CombatWindows` (+ spec),
  `CombatConfig`, `CombatService`.
- `references/camera.md` - one gameplay camera driver: follow, shoulder, lock-on, recoil with no
  drift, hand-off to cutscene and VFX cameras. Ships `GameCamera`.
- `references/input.md` - actions, not keys: keyboard, gamepad and touch, PreferredInput
  switching, rebinding. Ships `InputActions`.

Copy controllers WITHOUT the `.client` suffix (`Juice.luau`, not `Juice.client.luau`): Rojo
makes a `.client` file a LocalScript, and Knit then never loads it, silently.

---

## The type gate (luau-lsp), and what it will not fail on

`scripts/check_types.py` (run by `check.py`, about 3 s) generates `sourcemap.json`,
loads Roblox's current type definitions (cached in `defs/`, refreshed weekly) and
runs `luau-lsp analyze` over `src/`. It FAILS only on four classes, each one a real
bug every time it appeared in four real projects (2026-12-02):

| Class | Real example it caught |
|---|---|
| Unknown global | An obby connected `handleUseLifeRequest` 166 lines BEFORE its `local function` - the handler was nil |
| Unknown require | Another obby required `ReplicatedStorage.shared.Config`; the folder is `Shared` |
| DeprecatedApi | `Humanoid:LoadAnimation`, `wait()`, `SetPrimaryPartCFrame`, `Player:LoadCharacter` (message names the fix) |
| SyntaxError | anything that does not parse |

Every other type error is ADVISORY (counted, `check_types.py --verbose` lists
them). Do not turn them into failures: most are Knit's `KnitServer | KnitClient`
union and children found by name (`char.HumanoidRootPart`), 40-150 per project.
Read the advisory list when hunting a bug; a "Key 'Postion' not found in external
type 'Part'" there is a typo. `lune/` and `tests/` are not type-checked (Lune
requires and globals are not Roblox ones); gate 2 proves them by running them.
`--skip-types` turns the gate off; needs `luau-lsp` (pinned in the scaffold's
aftman.toml, or `aftman add --global JohnnyMorganz/luau-lsp@1.70.1`).

---

## Roblox's own skills: load them, don't guess

The Studio MCP serves Roblox-written `rbx-*` skills (perf profiling, streaming
conversion, ProcessReceipt audit, device and network simulation, runtime
debugging, unit tests for Instance-touching modules, analytics, live configs,
Open Cloud, docs search). They hold the CURRENT engine facts; this skill holds
the workflow. `references/roblox-official-skills.md` says which to load at which
moment and where they stop. Rule of thumb: before using an API you are not sure
is current, load `rbx-docs-search`; before calling a bug or lag "fixed", load
`rbx-debug` / `rbx-perf-profiling` and measure.

---

## When Studio is finally involved

`rojo serve`, then check the build stamp in Output. After that, the MCP is for
inspection only: `script_read` to confirm what Studio actually holds,
`script_grep` to find call sites, `get_console_output` for errors.

Two things to know about the boundary:

- `execute_luau`'s `require` is **cached**, so a changed module keeps running the
  old code. Verify via `.Source`, not by re-requiring.
- Play mode can be READ (`execute_luau` on the Server/Client DataModel: instances,
  attributes, LogService; not module state), so probe it for facts. The seams and
  input traps are in `create-roblox-game/references/mcp.md` rule 5. A human
  playtest is still evidence a probe cannot replace - on a previous build, the only
  defect that mattered came from a playtest, not from any automated verification,
  because the test stage was not a faithful stand-in for a live player character.
  Every gate here runs in edit mode and answers "is it there", never "does it
  work".
- **Read the Output before the first playtest of a session** (`get_console_output`).
  A runtime error is invisible everywhere else: the game keeps running and the
  only symptom is something not appearing. One Output line named a defect that
  rounds of screenshot guessing had missed (2026-09-18).
- **The user may be testing in the same Studio.** `get_studio_state` before every
  `start_stop_play`; stop every playtest you started as soon as your checks finish;
  never stop one you did not start. When the user reports a feel bug mid-play, attach a
  passive input recorder instead of touching their session (`traps.md`).
