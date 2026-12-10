# NPC and bot AI

Read this for anything that walks around on its own: enemies, guards, pets that follow, NPC
teachers and swimmers, and **bots that stand in for players** so a round can start when the
server is nearly empty (the house rule in `roblox-game-ideas/references/house_rules.md`).

The split is the same as everywhere else in this skill: **decisions are pure and proven by a
spec; the Roblox side only measures and moves.** An NPC that thinks in a Service is an NPC whose
every behaviour bug needs a playtest to find.

---

## Where it lives

```
src/shared/Core/NpcBrain.luau          state machine + think budget + bot fill  <- snippets/NpcBrain.luau
tests/NpcBrain.spec.luau               reaction, hysteresis, thrash, sleep, fill <- snippets/NpcBrain.spec.luau
src/shared/Config/NpcConfig.luau       every number (Brain / Budget / Fill / Driver) <- snippets/NpcConfig.luau
src/server/Services/NpcService.luau    the driver: perceive, path, move, budget, cleanup <- snippets/NpcService.luau
ServerStorage/NpcTemplates/            the rigs to clone (Humanoid + PrimaryPart), e.g. "Bot"
```

Copy all four unchanged. They pass every gate in a fresh scaffold (checked 2026-12-02: rojo
build, 12 NpcBrain tests + the scaffold's 3, luau-lsp with **zero** advisories in these files,
selene, stylua). Then tune `NpcConfig` and swap the spec's `CFG` for
`require("../src/shared/Config/NpcConfig").Brain` so a retune that breaks the feel fails in a
second. Game code calls `NpcService:Spawn(templateName, cframe)`, `NpcService:SetRoundActive(bool)`
at every round phase change, and sets `NpcService.OnAttack` to decide what a hit does.

**Not proven by the gates:** anything in Studio. Path following, jumps, the stuck window,
ownership and the think budget are written against the current API docs (below) and have not
been watched in a playtest. Do that before calling NPCs done (see "Checking it").

---

## Pick the decision model

| Use | When | Example |
|---|---|---|
| **FSM** (what NpcBrain is) | 2-6 states with obvious transitions | guard, chaser, wanderer, teacher, swimmer, round bot |
| **Hierarchical FSM** | several states share the same exits (stunned, dead, alerted from anywhere) | a parent state owns those exits; NpcBrain does this for Dead |
| **Utility scoring** | graded trade-offs: which target, heal or attack, which objective | usually INSIDE one FSM state, e.g. Combat picks a target by score |
| **Behaviour tree** | many prioritized, interruptible behaviours reused across enemy types | promote ONE state to a BT when its transitions no longer fit on a screen |
| **GOAP** | multi-step plans with preconditions | only when a BT cannot say it; plans are hard to debug |

Start with the FSM. A common end state is an FSM for the top modes (Idle, Combat, Dead) with
utility or a BT inside Combat. Whatever you pick stays a pure Core module with a spec.

---

## Brain and driver

| NpcBrain (pure, Core) | NpcService (Roblox, Service) |
|---|---|
| states, timers, awareness, memory of last known position | finds the nearest player, cone + raycasts -> `canSee` |
| hysteresis band, min time in state, reject-unreachable | PathfindingService, waypoints, `Humanoid:MoveTo` |
| Intent: Stand / MoveTo(x, z, run) / Attack(target) | turns the Intent into calls, owns the attack's consequence |
| think interval from distance; how many bots to add/remove | the scheduler, the Trove, spawn/despawn, network ownership |

The brain takes a **Perception of plain numbers** (`x`, `z`, `targetX`, `canSee`, `stuck`,
`pathFailed`, `health`) and a `dt`, and returns an **Intent**. No Vector3 (it is not a Lune
global), no `os.clock()` (time arrives as `dt`), no `math.random` (a seeded Park-Miller inside
the brain, so the spec can replay a wander route exactly).

**Death overrides everything. Every other transition waits for `MinStateTime`.** A dead brain
stays dead; the driver makes a new brain on respawn.

---

## Pathfinding

API facts, checked against create.roblox.com on 2026-12-02:

- `PathfindingService:CreatePath(params)`: `AgentRadius` 2, `AgentHeight` 5, `AgentCanJump`
  true, `AgentCanClimb` false, `WaypointSpacing` 4, `Costs` {} by default. Make ONE Path per
  NPC and reuse it; set the parameters per NPC type (a wide boss needs a bigger radius).
- `Path:ComputeAsync(start, finish)` **yields**. Call it in `task.spawn`, and drop the result if
  a newer request or a despawn happened meanwhile (the driver's `pathGen` counter).
- `Path.Status == Enum.PathStatus.Success` or it failed; `GetWaypoints()` returns `{}` on
  failure. **Waypoint 1 is where the NPC already stands**: start walking at 2.
- Limits from the guide: straight-line start to finish over **3,000 studs** fails; the search
  has a **20,000-node** budget that open worlds and mazes can exhaust first. Route far goals
  through intermediate goals.
- `Humanoid:MoveTo(pos)` **times out after 8 s** if the goal is not reached; the docs' fix is
  to call it again on an interval. The driver re-issues the current leg after `LegTimeout` (6 s).
  The walk also ends early on a new MoveTo, `Humanoid:Move()`, or a script setting the root's
  CFrame (a teleport or knockback cancels it).
- `Path.Blocked(blockedWaypointIdx)` **also fires for blocks behind the NPC.** Repath only when
  `blockedWaypointIdx >= currentWaypointIndex`, and only by flagging it: recomputing inside the
  handler (or recursively calling the follow function) stacks requests. The driver flags
  `needRepath` and the next think repaths, rate-limited by `RepathInterval`.
- `PathWaypointAction.Jump` waypoints need `humanoid.Jump = true` before the MoveTo.
- `Costs` keys are `Enum.Material` names or `PathfindingModifier.Label`s; default cost 1,
  `math.huge` = never. A modifier volume is anchored, `CanCollide = false`; `PassThrough` lets a
  path go through a door the NPC must still open. `PathfindingLink` (two Attachments + Label)
  needs a cheaper Cost than the way round and **custom handling of its waypoint Label** in the
  driver (`_advance`), or the NPC walks into the water it was meant to boat across. Climb
  waypoints have the label `Climb`.
- Moving collidable geometry (doors, platforms) rebuilds the navigation mesh. Make blockers
  `CanCollide = false` where gameplay allows.
- `ComputeRawPathAsync`, `ComputeSmoothPathAsync`, `EmptyCutoff` and `Path:GetPointCoordinates`
  are deprecated; the type gate fails on them.

The docs' own sample follows waypoints with `Humanoid:Move()` and a Heartbeat check. The driver
instead uses `MoveTo` per waypoint and advances on `MoveToFinished(reached)`, which keeps leg
advance independent of the think rate (a far NPC thinking once a second does not pause at every
waypoint). A `reached == false` is ignored: the stuck window and `LegTimeout` handle it, and a
`reached` further than `WaypointReach` from the current waypoint is a stale leg and ignored.

**Repath when:** the goal moved more than `RepathDistance` (4 studs), the path was blocked
ahead, or the waypoints ran out short of the goal. Never more than once per `RepathInterval`.
For many NPCs heading to one goal, share a path or use one flow field (Dijkstra from the goal)
instead of one A* each.

**Stuck:** wanted to move, moved less than `StuckDistance` (1.5) in `StuckWindow` (2 s). The
driver repaths and tells the brain `stuck`; after `MaxStuck` reports the brain abandons the
goal. `MaxRepaths` failed requests in a row become `pathFailed`, and the brain **rejects that
target for `RejectTime`**, or an NPC under a player on a roof flips Chase -> Wander -> Chase
forever. In seeded headless runs, log any bot that wanted to move 5 of 10 s and moved under 3
studs, with its seed and position.

---

## Network ownership: the server owns every NPC

A client that owns an NPC's assembly can set its position and velocity to anything, every frame:
teleport the boss into a wall, walk the shopkeeper away, fling players with it. So the driver
calls `root:SetNetworkOwner(nil)` (nil = server; it covers the whole connected assembly) after
the model is parented to Workspace, guarded by `root:CanSetNetworkOwnership()` (false plus a
reason for anchored parts). **Set it again after anything unanchors the rig** (a ragdoll that
re-welds). The Humanoid docs say the same from the other side: a server `Humanoid:Move()` call
only works while the server owns the assembly. Damage and rewards stay server-side either way
(`physics-and-ownership.md`).

---

## The budget

Starting points from the sources. Profile at max NPCs (MicroProfiler, `performance.md`) before
trusting any of them; capture a trace before blaming the AI loop at all.

| Lever | Starting point | In the code |
|---|---|---|
| Think rate by distance to the NEAREST player | 0.1 s within 90 studs, 0.5 s within 220, 1 s beyond | `Budget.ThinkTiers`, `FarInterval` |
| Sleep | nobody within 400 studs: stop, check every 2 s | `SleepBeyond`, `SleepCheck` |
| Time slice | at most 15 thinks per 10 Hz scheduler step; the rest go first next step | `MaxThinksPerStep` |
| Staggered phase | each NPC starts at a random offset so raycasts do not land on one frame | `nextThinkAt` at spawn |
| Perception | 5-10 Hz is enough; decisions read memory, never raycast themselves | the brain |
| Humanoid NPCs per server | 30 to start; measure | `Driver.MaxNpcs` |

Field measurements quoted by the sources (not this project): 10 active ragdoll NPCs plus corpses
cost about 0.25 ms physics and 0.6 ms heartbeat per frame; 40 NPCs drawn as client-side
anchored rigs cost about 0.2 ms client script per frame.

**Cheaper Humanoids:** disable states the NPC never uses (`SetStateEnabled` for Climbing,
Swimming, FallingDown... only ones you are sure of), fewer parts per rig (MeshParts), no
per-frame property writes from the server, and let clients play animations from a replicated
attribute (`State = "Run"`) instead of the server driving every track.

**Crowds (dozens to hundreds): no Humanoid at all.** Keep position, state and decisions as
server data (the same pure brain, ticked by the same budget) and replicate it at about 20 Hz.
Each client draws the crowd as anchored rigs moved with `workspace:BulkMoveTo` and an
`AnimationController`. Server physics only for bodies that must collide; damage stays
server-authoritative; gore and corpses client-only, with a collision group so players walk
through piles. Purely cosmetic crowds can be simulated per client from a server seed, as long as
no gameplay depends on where they are.

**Pooling:** reuse rigs instead of Clone/Destroy for frequent spawns, and reset EVERYTHING on
reuse (health, attributes, velocity, animations, network owner, `brain = NpcBrain.new`).
`BreakJointsOnDeath = false` on pooled Humanoids.

---

## Perception and hysteresis

- **Cheap to expensive:** distance, then view cone (dot product against the cosine of the half
  angle; skipped once engaged), then raycasts. Only NPCs that pass the cheap checks pay for rays.
- **Two rays, head then chest**, excluding the NPC's own model; seen if either reaches the target
  or nothing. One ray from one height fails behind low cover.
- **Memory, not omniscience.** The brain stores the last known position; when sight is lost it
  goes THERE, never to the live position. Search lingers `SearchTime`, then gives up.
- **Awareness meter = reaction delay.** It fills over `ReactionTime` at the edge of sight and
  twice as fast at point blank, and decays without sight. 0.2-0.5 s reads as fair.
- **A band, not a line.** Chase starts within `ChaseEnterRange` (40) and ends beyond
  `ChaseExitRange` (55); attack 5 / 7. A single threshold makes an NPC flicker on a target pacing
  along it.
- **Minimum time in state** (0.4 s) and a **grace without sight** (`LoseSightTime`, 1 s) so a
  pillar does not end a chase.
- **Thrash metric:** log transitions with timestamps (`brain.transitions`). More than about 2 per
  second for one NPC means the hysteresis is missing. The spec enforces "no two voluntary
  transitions within MinStateTime" over 300 s of random input.
- **Scarce objectives** (cover, items, the one ladder): claim them so a group does not converge
  on one, and give fixed objectives a no-progress timeout.

---

## Bots that stand in for players

The house rule says a game that needs other players ships with bots. A stand-in bot is judged by
players as a player, so it is held to player rules, not NPC rules.

**When they exist** (`NpcBrain.botFill`, specced):

- Fill the round up to `Fill.MinPlayers`, never more than `MaxBots`.
- **Never play to nobody.** Zero real players: every bot goes, even mid-round.
- **Join in the lobby, leave between rounds.** A bot appearing mid-round reads as fake; a bot
  vanishing mid-match empties the round under the players in it. A real player who joins
  mid-round displaces a bot at the next round boundary (`SetRoundActive(false)` reconciles).
- A dead bot respawns like a player would; that is not a mid-round join.

**How they behave:**

- **Same body, same rules.** Same rig shape, same speed as your players' real measured speed
  (`RunSpeed`; 16 is the Roblox default WalkSpeed), same cooldowns, same damage path through the
  server. One field case: 8.5 studs/s read as obviously bot-like, 11 felt right; measure yours.
- **Human reaction.** 0.15-0.5 s before reacting, aim error and misses, and a reason to break
  off (the reject timer, the give-up band). A bot that never misses is worse than no bot.
- **They play the objective,** not just the nearest player: give the brain objective states
  (capture, collect, deliver) as the game needs, with their own specs.
- **Names and scoreboards.** `Humanoid.DisplayName` from `BotNames`; your own scoreboard must
  list them, because bots are not in `Players` and never appear in the Roblox player list or the
  server's player count. Keep bots out of analytics and retention numbers.
- **Cost.** Each bot is a full server-simulated Humanoid; they count against `MaxNpcs`.

---

## Checking it

1. **Gates.** The spec proves the rules: reaction delay, the band, no flicker, reject timer,
   sleep tiers, bot fill. Add a spec for every behaviour a playtester argues about.
2. **In Studio, log transitions** from the driver with a tag (`[Npc] npc3 Chase->Search 12.4s`)
   and read them through LogService; count per NPC per second for thrash.
3. **Look at the paths.** Studio's navigation mesh visualization shows where agents can go and
   why a path fails; draw the waypoints as small neon parts while debugging.
4. **A human runs what no probe shows:** hiding behind a pillar, standing on a roof the NPC
   cannot reach, a door closing on a path, 30 NPCs with one player at the far edge, and a real
   player joining a bot-filled lobby and then mid-round.
5. **MicroProfiler at max NPCs** before and after any budget change.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| NPC stops dead after ~8 s on a long walk | `MoveTo` timed out | short legs (waypoints) + re-issue MoveTo before 8 s |
| NPC pauses at every waypoint | waypoint advance tied to a slow think | advance on `MoveToFinished` |
| NPC jitters between chase and idle | one threshold, no dwell | enter/exit band + `MinStateTime` |
| Chase ends behind every pillar | sight lost = chase lost | `LoseSightTime` grace, go to last known |
| NPC always knows where you are | reads the live position | memory: last known position only |
| NPC walks in place against a wall | stale path, no stuck check | progress window -> repath -> give up |
| NPC under a roof camper loops forever | unreachable target re-chased at once | `pathFailed` + `RejectTime` |
| Repath storm, server spikes | recompute inside `Blocked`, or every think | flag only; `RepathInterval`; only blocks ahead |
| NPC teleports or gets flung | a client owns its assembly | `SetNetworkOwner(nil)`, again after unanchor |
| Path fails at range | over 3,000 studs or node budget | intermediate goals |
| Path fails to a valid-looking spot | goal in the air / inside a part | ground the goal (raycast down) |
| NPC walks into water instead of using the boat link | Label ignored | handle `wp.Label` in the driver |
| Server heartbeat drops as NPCs grow | every NPC thinks at 60 Hz | distance tiers, sleep, time slice; crowd rigs past ~30 |
| All NPCs freeze after one error | unguarded loop | one guarded think per NPC (`Guard.luau` idea) |
| Bot obviously a bot | instant reactions, perfect aim, wrong speed | ReactionTime, aim error, measured player speed |
| Lobby fills with bots and nobody plays | bots kept for zero real players | `botFill` -> 0 when no real players |

Where this differs from the sources: decisions are one pure Core module with a Lune spec (the
sources keep them in the server script or suggest a pure function without a harness), waypoint
advance is event-driven, numbers live in Config, and bot fill rules are specced.

---

## Sources

- TabooHarmony/roblox-brain, `skills/gameplay/roblox-npc-ai/SKILL.md`, MIT, read 2026-12-02
  (MoveTo timeout, Blocked behind the agent, waypoint labels, path limits, crowd rigs, think
  rates, field measurements, human-likeness case).
- gamedev-skills/awesome-gamedev-agent-skills, `skills/disciplines/game-ai` (SKILL.md and
  `references/fsm-perception-steering.md`), Apache-2.0, read 2026-12-02 (FSM vs BT vs utility,
  perception order, hysteresis band and dwell, thrash metric, stuck window, reaction delay).
- EL4CTEO/roblox-skills, `skills/roblox-npc-ai/references/scaling-npcs.md`, MIT, read
  2026-12-02 (pooling and reset, AnimationController mobs, attribute-driven animation,
  client-simulated cosmetic crowds, server ownership after parenting).
- create.roblox.com, read 2026-12-02: PathfindingService, Path, Humanoid (MoveTo, Move,
  EvaluateStateMachine), BasePart (SetNetworkOwner, CanSetNetworkOwnership), and the
  "Character pathfinding" guide (agent parameters, modifiers, links, 3,000-stud and 20,000-node
  limits).
