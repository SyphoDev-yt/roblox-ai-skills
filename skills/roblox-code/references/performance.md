# Performance

Read this when a game lags, stutters, hitches, rubber-bands, runs out of memory, or someone asks
to optimise or profile. **Measure first.** Every guess about Roblox performance made without a
profiler has a good chance of being backwards (`patterns.md` says the same in one line; this is
the long version).

---

## The loop

1. **Turn the complaint into a number.** 60 FPS is 16.67 ms per frame, 30 FPS is 33.3 ms. The
   server also runs at 60 Hz, so the server has 16.67 ms per frame **for every player at once**.
2. **Find a repeatable worst case**: the full server, the biggest fight, the densest part of the
   map. Write down how to reproduce it.
3. **Decide which machine is slow** (table below). Fixing the client does nothing for a slow
   server, and the reverse.
4. **Profile, then fix the single biggest cost.** Prefer doing less work (run less often, skip
   what is far away, cache) over polishing a hot line.
5. **Re-measure the same scene on the same device**, three runs. Keep the change or revert it
   on the numbers.
6. **Report** the scene, the device, before and after (average and worst frame, in ms), the
   bottleneck and the fix. Say what was measured in Studio and what still needs a real device.

**Read milliseconds, not FPS.** Studio and the default client cap at 60 FPS, so a 4 ms frame
and a 15 ms frame both read "60". The MicroProfiler shows the real frame time.

**Studio is not the device.** Studio runs server and client on one machine, on a desktop. Profile
a published test place on a mid-range phone before calling something fast. The Device Emulator
changes screen size, not CPU speed.

---

## Which side is slow

| What players see | Likely side | First look |
|---|---|---|
| Low FPS on some devices, fine on others | client render or client scripts | MicroProfiler on that device |
| Everyone lags at once; actions land late; physics rubber-bands | server | Developer Console server stats, server MicroProfiler |
| Smooth FPS but actions land late for one player | network | Developer Console Network; payload sizes |
| Fine for 10 minutes, then worse and worse | memory or a leak | Developer Console Memory, trend over time |
| One hitch when an effect or area first appears | first-use loading | MicroProfiler spike; preload or pool |

---

## Tools

**MicroProfiler** (Ctrl+F6 in Studio and the desktop client; Ctrl+P pauses it). A per-frame
timeline of every engine and script job. Label your own code so it shows up by name:

```lua
debug.profilebegin("FlockService.tick")
self:_tick(dt)
debug.profileend()
```

Begin and end must pair in the same thread, with no yield between them. On mobile, turn the
MicroProfiler on in the in-game settings and open the address it shows from a desktop browser on
the same network (from the docs; not re-tested here). For the server, the Developer Console's
MicroProfiler tab records a server dump.

**Script Profiler.** Which functions take the time, aggregated, rather than one frame. In Studio
from the View tab, and in a live game from the Developer Console for client and server (tab
names as last seen; Roblox moves them).

**Developer Console** (F9, or `/console` in chat). Switch between Client and Server at the top;
server views need edit rights on the experience.

- *Memory*: totals by category (place memory breaks down into instances, script heap, physics,
  meshes, textures, sounds). Watch the **trend over 10-15 minutes**, not one number. A line that
  only goes up is a leak.
- *Scripts*: activity per script. A script near the top every frame is the place to look.
- *Network*: data in and out per client.
- *Server stats*: includes the server heartbeat. A healthy server holds about 60 per second
  under load.

**Stats service**, for numbers you log yourself. Properties used by `snippets/PhysicsMeter.luau`
(`ContactsCount`, `MovingPrimitivesCount`, `PhysicsSendKbps`, `PhysicsReceiveKbps`) are proven
in this skill. Others worth logging: `HeartbeatTimeMs`, `PhysicsStepTimeMs`, `InstanceCount`,
`PrimitivesCount`, `DataSendKbps`, `DataReceiveKbps`, `Stats:GetTotalMemoryUsageMb()`. Read
them once in Studio first; **a nil read is a failure, not a zero** (`traps.md`, "a verifier
that cannot find its target must fail").

**Server heartbeat, measured directly.** Count `RunService.Heartbeat` steps over 10 seconds on
the server and keep the worst `dt`. Rate well below 60, or worst `dt` above about 50 ms, means
the server is the bottleneck. Log it as a tagged line and read it with `get_console_output`, or
read it live with `execute_luau` on the Server DataModel during play.

**Physics step:** `snippets/PhysicsMeter.luau` times PreSimulation to PostSimulation directly,
because Studio's FPS hides the physics cost.

---

## Budgets (starting points, not Roblox limits)

| Thing | Starting budget | Why |
|---|---|---|
| Client frame | 16.67 ms at 60 FPS; leave 20-30% headroom on mobile | phones throttle when hot |
| One server Service's Heartbeat work | under 1 ms per frame at max players | 16.67 ms is shared by every service and physics |
| Server heartbeat | about 60/s steady under a full server | below it, everything lands late |
| Client memory | flat after the first 2 minutes | rising = leak |
| Remote data to one client | keep it small and steady; a common rule of thumb is under 50 KB/s | rule of thumb, not a documented limit |

Put these numbers in a comment next to the system they budget, so the next change is measured
against them.

---

## Fixes, in the order they usually pay

### 1. Do less on Heartbeat

- **Run less often.** AI, pathfinding, proximity checks and UI refreshes rarely need 60 Hz.
  10 Hz is often plenty. The rate goes in Config.
- **Time-slice.** Process N items per frame from a list instead of all items every frame. The
  "which slice is next" arithmetic is a pure Core function with a spec.
- **Skip the far away.** Do not update what no player can see.
- **Tags, not tree walks.** `CollectionService:GetTagged` instead of `GetDescendants` each frame.
- **Cache `require` and `GetService` results** at the top of the file.
- **Parallel Luau** (Actors, `task.desynchronize`) only after the profiler says one script is
  the cost. Most Instance writes must happen in serial.

### 2. Physics cost

- **Anchor everything that does not move.** Anchored static parts cost almost nothing to
  simulate; unanchored ones cost every step.
- **Decoration off:** `CanCollide`, `CanTouch` and `CanQuery` false on parts nothing interacts
  with (`physics-and-ownership.md`).
- **Simpler collision on meshes:** `CollisionFidelity = Box` or `Hull` for decoration;
  `PreciseConvexDecomposition` only where the exact shape matters.
- **Watch `MovingPrimitivesCount` and `ContactsCount`.** Piles of loose debris are the classic
  server killer. Despawn it, anchor it after it settles, or make it client-only.
- **Server ownership is not free.** Every assembly the server owns is simulated on the server.

### 3. Part counts and rendering

- **Fewer, bigger pieces.** Many small parts cost more than one mesh of the same shape.
- **Reuse meshes and textures.** Copies of the same MeshId and TextureID are cheaper to draw than
  the same number of unique ones.
- **Small parts:** `CastShadow = false`. Large transparent and overlapping effects cost
  fill-rate on phones.
- **Particles:** lower `Rate` and `Lifetime` before anything else. Effects run on the client and
  fail inert (standing rule 4).

### 4. StreamingEnabled

With `Workspace.StreamingEnabled`, each client only holds the parts of the map near it. That cuts
client memory and join time on big maps. It has a cost in code: **a part the server can see may
not exist on a client.**

- Set it on disk, not in Studio (standing rule 1): `Workspace.$properties` in
  `default.project.json`. Checked: `rojo build` writes `StreamingEnabled`,
  `StreamingMinRadius` and `StreamingTargetRadius` from there (2026-12-01).
- **Client code must fail inert when an instance is missing.** `WaitForChild` with a timeout,
  then return. Never index a deep path from a Controller.
- Models the client needs whole: `ModelStreamingMode = Atomic`. Models it must always have:
  `Persistent`. Keep the persistent set small, or streaming saves nothing.
- Before teleporting a player across the map, `player:RequestStreamAroundAsync(position)` on
  the server, so they do not land in a void.
- A "works in Studio, breaks live" bug on a big map is often streaming. Studio play loads close
  to everything.

### 5. Pooling

Creating and destroying instances in a hot loop costs CPU, and on the server every new instance
is sent to every client.

- **Pool** projectiles, damage numbers, shells and hit markers: create N at load, hand them out,
  return them instead of destroying.
- A parked pooled part: anchored, all three Can* flags off, moved far out of view. Moving many at
  once: `workspace:BulkMoveTo(parts, cframes)`.
- **Cosmetics on the client.** A server-spawned effect replicates to every player; a
  client-spawned one costs nothing on the network. The server fires one remote ("hit at X") and
  each client draws it.
- Every pool entry is reset on return (velocity, transparency, connections). A Trove per entry
  makes that one call.

### 6. Network

- **Batch.** One remote carrying twenty positions beats twenty remotes, by a lot (`patterns.md`).
- **Send changes, not state.** Fire when a value changes, not every frame.
- **Do not move many parts from the server every frame.** Each property change replicates. Send
  the target once and let clients tween.
- **High-frequency cosmetic updates** can use an `UnreliableRemoteEvent`. Declare it in
  `Net.luau` like any other remote, and **never** use it for gameplay state: packets can be
  dropped or arrive out of order. Payloads are small (about 900 bytes at last check; verify
  before relying on it).
- Physics replication is separate: `Stats.PhysicsSendKbps` / `PhysicsReceiveKbps`.

### 7. Memory leaks

- **Every connection is destroyable** (Trove, `patterns.md`). A rejoining player must not leave
  one of everything behind.
- **Tables keyed by Player are cleared on `PlayerRemoving`.**
- **`Destroy()`, not just `Parent = nil`.** An unparented instance still referenced from a table
  stays in memory with all its connections.
- A leak shows as `InstanceCount` or script memory rising across rounds. Log both at the start
  of every round.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| "Optimised" but nothing changed | fixed the wrong side, or read FPS at the 60 cap | MicroProfiler ms; triage first |
| Server lags with a full server only | per-player Heartbeat work | run less often, time-slice |
| Server lags after an explosion | hundreds of loose parts | despawn, anchor when settled, client-only debris |
| Phone hot, FPS drops after minutes | no headroom, heavy effects | budget with 20-30% headroom |
| Client crashes on a big map | the whole map in memory | StreamingEnabled |
| Controller errors only in live games | streamed-out instance | `WaitForChild` with timeout, fail inert |
| Memory climbs every round | connections or tables never cleared | Trove; clear on leave; `Destroy()` |
| Hitch the first time an effect plays | assets loaded on first use | preload, or a pooled warm copy |
| Everything late, FPS fine | too much remote data | batch, send deltas, client-side cosmetics |

What was dropped from the source: everything about Godot, Unity and Unreal (draw calls,
instancing, GC, shader caches, CI frame-time scripts). Its pointer to Studio's own profiling skills
is now followed: `rbx-perf-profiling` and `rbx-scene-analysis`, routed in `roblox-official-skills.md`. What was added: the server-side view (heartbeat,
replication, ownership), StreamingEnabled, and the house rules (Config, Core, client-side
cosmetics, LogService as the first channel).

Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), performance-optimization, 2026-12-01.
