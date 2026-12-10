# Physics and network ownership

Read this for anything that moves physically, any hit detection, collision groups, and any
unanchored part a player can touch. Also when parts fall through, jitter or fling, `Touched` is
unreliable, a ray hits the shooter, or BodyMovers need replacing.

Character movement code and the Humanoid state machine are in `traps.md` ("A grounded Humanoid
fights scripted velocity"). This file is about everything else that simulates.

---

## Pick the mechanism first

| Goal | Mechanism |
|---|---|
| Sustained physical interaction | unanchored assembly + constraint movers |
| One-off push | `ApplyImpulse` / `ApplyAngularImpulse` |
| Moving platform, door, path | anchored, scripted `PivotTo` / CFrame, with a stated passenger rule |
| Hit test | **server** `Raycast`, `Shapecast` family, or overlap query, with explicit params |
| Trail, recoil, debris, shake | client only, cosmetic, never gameplay (standing rule 4) |

`.Touched` is neither reliable nor secure as a hit detector. It misses fast movers, fires
several times per contact, and a client that owns the part can fake it.

---

## Assemblies

- Parts joined by welds or rigid constraints form **one assembly**. Force, impulse, velocity,
  mass and network ownership act on the assembly, through its `AssemblyRootPart`.
- **One anchored part anchors the whole assembly.** "My welded mechanism will not move" is
  nearly always this.
- **Size forces from mass, not trial values:** `force = AssemblyMass * acceleration`,
  `impulse = AssemblyMass * deltaVelocity`. Keep the acceleration in Config; read
  `AssemblyMass` at the edge. The arithmetic is a Core function on scalars.
- **BodyMovers are deprecated.** Migrate when you touch that system:

| Old | New |
|---|---|
| `BodyVelocity` | `LinearVelocity` (`VelocityConstraintMode` `Line` or `Plane` for zeroed axes) |
| `BodyPosition` | `AlignPosition` (`ForceLimitMode = PerAxis` for per-axis force) |
| `BodyGyro` | `AlignOrientation` |
| `BodyAngularVelocity` | `AngularVelocity` |
| `BodyForce` / `BodyThrust` | `VectorForce` |

Keep the old coordinate space, force limits and attachment geometry, and measure the behaviour
after. Renaming classes is not a migration.

- **Temporary constraints are a leak.** Create the constraint, its attachments and its
  connections in one Trove and destroy them together.
- **Never move a welded model by setting part CFrames.** `PivotTo` the model (see `traps.md`).

---

## Collision groups and the three flags

Decide three flags separately for every role of part:

| Flag | Controls |
|---|---|
| `CanCollide` | physical response |
| `CanTouch` | `Touched` / `TouchEnded` participation |
| `CanQuery` | whether spatial queries see it (subject to the query's params) |

A trigger volume: `CanCollide = false`, `CanTouch` or `CanQuery` on. Pure decoration: all three
off where possible, which also saves physics and query cost (see `performance.md`).

Collision groups the house way:

- **Names declared in one place**, like remotes in `Net.luau`: a `CollisionGroups` table in
  Config, one line per group, with a comment saying what collides with what.
- **Registered once, from one Service, in `KnitInit`**, so no other script can assign a group
  before it exists:

```lua
function CollisionService:KnitInit()
	for _, name in Config.CollisionGroups.Names do
		PhysicsService:RegisterCollisionGroup(name)
	end
	for _, pair in Config.CollisionGroups.NoCollide do
		PhysicsService:CollisionGroupSetCollidable(pair[1], pair[2], false)
	end
end
```

- Assign with the string property: `part.CollisionGroup = "Projectiles"`.
- The old `PhysicsService:CreateCollisionGroup` / `SetPartCollisionGroup` are deprecated. Do
  not count on selene to catch them: a test file calling `CreateCollisionGroup` passed the
  scaffold's selene config with 0 warnings (checked 2026-12-01). Grep for them instead.
- There is a hard cap on groups (32 at last check; `PhysicsService:GetMaxCollisionGroups()`
  returns it). Plan the matrix before adding groups.
- **Uncertain:** the source says groups are now registered on `Workspace` / `WorldRoot` (a
  `WorldModel` keeps its own matrix unless `UseWorkspaceCollisionGroups` is on), and that only
  the old `Create...` family on PhysicsService is deprecated. The PhysicsService
  `RegisterCollisionGroup` family above is the one roblox-code knows works. Check the
  Collisions page before switching.

---

## Queries

| Need | Query |
|---|---|
| First surface along a line | `workspace:Raycast(origin, direction, params)` - direction length is the range |
| A moving volume (fast projectile, sword arc) | `Blockcast`, `Spherecast`, `Shapecast` per step |
| Everything inside a static volume | `GetPartBoundsInBox`, `GetPartBoundsInRadius` (bounding boxes, cheap) |
| Exact overlap with a part's shape | `GetPartsInPart` (exact, costs more) |

```lua
-- Server. Origin and direction come from server-known character and weapon state.
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
params.FilterDescendantsInstances = { shooterCharacter }
params.CollisionGroup = "WeaponQuery"
params.IgnoreWater = true

local result = workspace:Raycast(muzzle, aim.Unit * Config.Weapon.Range, params)
if result then
	local model = result.Instance:FindFirstAncestorOfClass("Model")
	local humanoid = model and model:FindFirstChildOfClass("Humanoid")
	if humanoid and self:_canDamage(shooter, model) then
		humanoid:TakeDamage(Config.Weapon.Damage)
	end
end
```

- **A raycast from a client-supplied origin is not validation.** The client may send an aim
  direction as a request. The server builds the origin from the character it knows, and checks
  range, angle and cooldown (the `MAX_REACH` pattern in SKILL.md).
- **Overlap queries return several parts per target.** Deduplicate by model, or one swing hits
  a character six times. Set `OverlapParams.MaxParts` to bound the result.
- `OverlapParams.RespectCanCollide = true` switches the query from `CanQuery` to `CanCollide`.
  Set it on purpose or it silently overrides your flag policy.
- **Reuse params** when the filter is stable. Rebuild the filter when characters respawn, or the
  filter holds a dead model and the ray starts hitting the shooter again.
- Validation maths (distance, angle between aim and target, time since last swing) is pure: a
  Core module on `(x, y, z)` scalars with a spec for the boundary, like `Flock.strays`.

---

## Network ownership

The server or one client simulates each unanchored assembly. By default the engine hands
ownership of nearby unanchored assemblies to the closest player, and each player owns their own
character.

**What a client owner can do**, which is why ownership is a security decision:

- set the assembly's position and velocity to anything, every frame;
- fling other players' characters by ramming them with a part it owns;
- fire `Touched` on demand, for any part its assembly can reach;
- carry a "collectible" to wherever the reward triggers.

So:

1. **Consequences stay on the server.** Score, damage, rewards and purchases never come from a
   client-owned contact. Use a server query plus server checks.
2. **Server-own gameplay-critical loose assemblies**: `part:SetNetworkOwner(nil)` on the
   server. It errors on an anchored part; check `part:CanSetNetworkOwnership()` first.
3. **Re-check after anchoring changes.** Anchoring and unanchoring can drop the ownership you
   set. Set it again after unanchoring.
4. **Vehicles:** decide which occupant owns the assembly and what happens on seat change, death
   and disconnect. Write it down; do not leave it to automatic assignment.
5. **Measure the cost.** Server ownership moves simulation onto the server and adds input
   latency for players. Physics replication shows in `Stats.PhysicsSendKbps` /
   `PhysicsReceiveKbps` (see `snippets/PhysicsMeter.luau`).

This matches the house exception in SKILL.md: character **movement** can be client-owned
because server movement feels awful, but its consequences are server-checked.

**Uncertain, from the source (not re-verified here):** a Server Authority mode
(`Workspace.AuthorityMode = Server`) reached full release in July 2026. The server owns
simulation and clients predict nearby assemblies with rollback, and predicted forces should be
driven from `RunService:BindToSimulation()` on both sides rather than `Heartbeat`. If a project
turns it on, re-read the Creator Hub page before writing any custom physics, and expect existing
physics scripts to need changes. The house rules above still hold.

---

## Checking it

- **Static facts in edit mode** over MCP `execute_luau`: `AssemblyRootPart`, `AssemblyMass`,
  `Anchored`, `PhysicsService:CollisionGroupsAreCollidable(a, b)`, and one test query against
  placed geometry.
- **Ownership only exists while the game runs**, and reading it live is slow (see
  `traps.md`; `execute_luau` on the Server DataModel can call `GetNetworkOwner()` during play). Log it with a tagged line from the server (`[Cart] owner = nil`), read it through
  LogService, and turn on Studio's "Are Owners Shown" / "Are Assemblies Shown" visualizations
  (File > Studio Settings > Physics) for the human tester.
- **A human runs the cases a single client cannot show:** two players touching one object,
  ownership hand-off as a player walks up, disconnect while owning, fast and slow movers, and a
  welded multi-part assembly as well as a single part.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| Welded mechanism will not move | one part anchored | anchor only world roots |
| Force far too strong or weak | mass ignored | `AssemblyMass * acceleration` |
| Fast projectile passes through | discrete contacts | swept cast per step |
| Ray hits the shooter or effects | no filter or query group | explicit params; rebuild filter on respawn |
| One swing damages a target 6 times | overlap returned every body part | deduplicate by model; per-swing id |
| Exploiter collects every coin | client owns the coin, reward on `Touched` | server query + server-owned |
| Players get flung | a client-owned assembly rams them | server-own it, or collision group |
| Trigger blocks players / queries miss it | the three flags conflated | set each flag by role |
| "Collision group does not exist" | assigned before registered | register once in `KnitInit` |
| Attachments pile up | temporary constraint not cleaned | one Trove per constraint |

Where this differs from the source: groups are declared in Config and registered from one Knit
service, validation maths is a Core module, and checking follows roblox-code's play-mode rules.

Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), roblox-physics, 2026-12-01.
