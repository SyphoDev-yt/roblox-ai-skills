# Combat timing contract

Read this for any melee or ability combat: M1 strings, heavies, dodges, cancels, combos, and
"the hit landed on my screen but did no damage" / "exploiters hit through the whole swing".

A move is **data**: how long it winds up, when it can hit, how long it is committed, when it can
be cut into another move. The animation, the client's hit check and the server's validation all
read the SAME numbers, so they cannot drift apart. The contract is the standard engine-neutral one
(anticipation, authoritative active window, recovery, allowed cancels), made executable for Roblox.

---

## Where it lives

```
src/shared/Core/CombatWindows.luau        <- snippets/CombatWindows.luau (pure)
tests/CombatWindows.spec.luau             <- snippets/CombatWindows.spec.luau
src/shared/Config/CombatConfig.luau       <- snippets/CombatConfig.luau (every move)
src/server/Services/CombatService.luau    <- the service below
src/shared/Net.luau                       + "Attack", "HitClaim", "HitConfirm", "Impulse"
```

The config is replicated on purpose: the client plays anticipation from the same numbers. The
spec requires the shipped `CombatConfig`, so a retune that breaks the pacing fails in a second.

---

## A move

```lua
Jab = {
	Startup = 0.12,  -- anticipation: [0, 0.12) no hit can land
	Active = 0.08,   -- active:       [0.12, 0.20) the ONLY time a hit is accepted
	Recovery = 0.3,  -- recovery:     [0.20, 0.50) committed
	Cancel = { From = 0.38, To = 0.5, Into = { "Cross", "Dodge" } },
	HitStop = 0.065, Damage = 6, Range = 6, Knockback = 0, Tier = "Medium",
},
```

`CombatWindows.validate` refuses a move with no active window, non-finite times, or a cancel that
opens before recovery. Pacing the spec pins on every shipped attack (from `r6-force.md`):

- the hit lands 20-50% through the move (about a third for a chained M1, half for a heavy);
- a cancel into another attack opens at 0.35 s or later (chained M1s ~0.4 s apart read; 0.35
  blurs together);
- hit-stop 60-120 ms.

**The animation spans the data, not the other way round.** Play each clip at
`CombatWindows.playbackSpeed(track.Length, move)` so its `Hit` marker lands at `Startup`.
`Length` is 0 until the clip loads; the function returns 1 then instead of infinity. Author the
clip with the hit about where the data puts it (the rigging-animation contract names the markers
`active_start`, `active_end`, `hit`, `cancel_ok`); markers are cosmetic triggers on the client,
never the gameplay clock (see `roblox-animation/references/runtime.md`).

---

## The server's clock and the latency allowance

The server timestamps a move when it ACCEPTS the `Attack` request, with its own clock. A later
`HitClaim` is checked at `moveTime = now - startedAt - frozen`:

- **Both packets travel client to server, so their latencies mostly cancel.** The client starts
  the move at c0 and claims the hit at c0 + t; they arrive at c0 + L1 and c0 + t + L2, so the
  server sees t + (L2 - L1). What is left is JITTER, not a round trip. Allowing a full ping on
  each edge would hand anyone who lags on purpose a free, much wider window.
- So the slack is small: `allowance = min(Max, Base + PerPing * ping)` = 50 ms plus half the
  measured ping, capped at 150 ms (`Player:GetNetworkPing()` on the server; a NaN or negative
  ping gets the base). The spec pins `Max <= 0.2`.
- **Hit-stop shifts the clock.** A landed hit pauses the client's animation (`game-feel.md`), so
  everything after it reaches the server that much later. The service adds each landed hit's
  freeze with `CombatWindows.addFreeze` (overlapping freezes count once) and subtracts it. Without
  that, a heavy's second target, reached 0.39 s into the move after a 120 ms freeze, arrives at
  0.51 s wall time and is refused as "late" (the spec reproduces it).

`canStart` is the same contract for the NEXT move: allowed when idle, when the current move is
over (within slack), or inside its cancel window into a listed move. That one check is the rate
limit: spamming `Attack` does nothing until the move allows it.

---

## Who detects the hit

| Option | How | When |
|---|---|---|
| Client claims, server validates (below) | client queries during its active window, sends `HitClaim(target)`; server checks window, range, alive, once per swing | M1 / battlegrounds melee: responsive for the attacker |
| Server detects | server runs the shape query each Heartbeat while `phase(move, t) == "active"` | slow heavies, NPC attacks, anything an exploit would love |

Either way the server applies damage and knockback. The client-side query (a `Blockcast` or
`GetPartBoundsInBox` in front of the root, deduplicated by model) is in
`physics-and-ownership.md`, "Queries".

```lua
--!strict
-- CombatService - the server half of the combat timing contract (references/combat-timing.md).
-- The client asks to start a move and later claims a hit; the server owns the clock, the
-- windows, range, damage and knockback.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Knit = require(ReplicatedStorage.Packages.Knit)
local Net = require(ReplicatedStorage.Shared.Net)
local CombatConfig = require(ReplicatedStorage.Shared.Config.CombatConfig)
local CombatWindows = require(ReplicatedStorage.Shared.Core.CombatWindows)

type Swing = {
	move: CombatWindows.Move,
	data: any,
	startedAt: number,
	frozen: number,
	freezeEnds: number,
	hit: { [Model]: boolean },
}

local CombatService = Knit.CreateService({
	Name = "CombatService",
	_swings = {} :: { [Player]: Swing },
})

function CombatService:KnitInit()
	self._confirm = Net.server("HitConfirm")
	self._impulse = Net.server("Impulse")
	Net.server("Attack").OnServerEvent:Connect(function(player: Player, moveName: unknown)
		self:_attack(player, moveName)
	end)
	Net.server("HitClaim").OnServerEvent:Connect(function(player: Player, target: unknown)
		self:_hit(player, target)
	end)
	Players.PlayerRemoving:Connect(function(player: Player)
		self._swings[player] = nil
	end)
end

function CombatService:_slack(player: Player): number
	return CombatWindows.allowance(CombatConfig.Allowance, player:GetNetworkPing())
end

function CombatService:_attack(player: Player, moveName: unknown)
	if typeof(moveName) ~= "string" then
		return
	end
	local data = CombatConfig.Moves[moveName]
	if not data then
		return -- unknown move: a request, not a fact
	end
	local now = os.clock()
	local current = self._swings[player]
	local t = if current then CombatWindows.moveTime(current.startedAt, now, current.frozen) else 0
	if not CombatWindows.canStart(current and current.move, t, moveName, self:_slack(player)) then
		return -- spam, or a cancel the move does not allow
	end
	self._swings[player] =
		{ move = data, data = data, startedAt = now, frozen = 0, freezeEnds = 0, hit = {} }
end

function CombatService:_hit(player: Player, target: unknown)
	local swing = self._swings[player]
	if not swing or typeof(target) ~= "Instance" or not target:IsA("Model") then
		return
	end
	if swing.hit[target] then
		return -- one hit per target per swing
	end
	local now = os.clock()
	local t = CombatWindows.moveTime(swing.startedAt, now, swing.frozen)
	if not CombatWindows.hitAccepted(swing.move, t, self:_slack(player)) then
		return
	end
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	local targetRoot = target:FindFirstChild("HumanoidRootPart")
	local humanoid = target:FindFirstChildOfClass("Humanoid")
	if not root or not root:IsA("BasePart") or not targetRoot or not targetRoot:IsA("BasePart") then
		return
	end
	if not humanoid or humanoid.Health <= 0 or target == char then
		return
	end
	local data = swing.data
	if (targetRoot.Position - root.Position).Magnitude > data.Range + CombatConfig.RangeSlack then
		return
	end

	swing.hit[target] = true
	humanoid:TakeDamage(data.Damage)
	swing.frozen, swing.freezeEnds =
		CombatWindows.addFreeze(swing.frozen, swing.freezeEnds, now, data.HitStop)
	if data.Knockback > 0 then
		local flat = (targetRoot.Position - root.Position) * Vector3.new(1, 0, 1)
		local dir = if flat.Magnitude > 0.01 then flat.Unit else root.CFrame.LookVector
		local dv = dir * data.Knockback + Vector3.new(0, data.Knockback * 0.3, 0)
		local victim = Players:GetPlayerFromCharacter(target)
		if victim then
			self._impulse:FireClient(victim, dv) -- its owner applies it (Juice._onImpulse)
		else
			targetRoot:ApplyImpulse(dv * targetRoot.AssemblyMass) -- server-owned NPC
		end
	end
	-- Everyone else plays the juice from this; the attacker already played it on its own claim.
	self._confirm:FireAllClients(char, target, data.Tier)
end

return CombatService
```

What it does NOT trust: the move name until it is in `CombatConfig`, the target until it is a
live Model with a Humanoid in range (`Range + RangeSlack`, for the target moving since the
client saw it), and the claim until it falls in the window. One hit per target per swing.
Add a per-player cap on `HitClaim` rate if a game allows many targets per swing.

## Client side, in order

1. `InputActions.Pressed` "Attack" (or `TakeBuffered("Attack")` when the current move's cancel
   window opens, so a press 150 ms early still chains).
2. Check `canStart` locally with slack 0 (predict), play the clip at `playbackSpeed`, fire
   `Attack(moveName)`.
3. During the active window, query, and on a new target fire `HitClaim(target)` and play
   `Juice:Impact(move.Tier, { myCharacter, target })` at once.
4. Movement during a move (root slowed, turning locked) is a design choice per move; write it in
   the move's data, not in the controller.

---

## Symptoms

| Symptom | Cause | Fix |
|---|---|---|
| Hits through the whole recovery | server accepts any claim while "attacking" | `hitAccepted` on the active window |
| Laggy players' real hits refused | slack zero, or hit-stop not subtracted | jitter slack; `addFreeze` |
| Lagging on purpose widens the window | slack = full round trip | `allowance`, capped |
| M1 spam outpaces the animation | no server start check | `canStart` |
| Animation hits before/after the damage | clip timed separately from data | `playbackSpeed`; data is the contract |
| One swing hits a target 3 times | no per-swing dedupe | `swing.hit[target]` |

**Untested:** the windows are proven by the spec; whether 50 ms + ping/2 is the right slack on
real mobile connections is not. Log refused claims (`early`/`late` with the move time) in the
first playtest and tune `Allowance` in Config from those numbers, not by feel.

Contract adapted from a general rigging and animation reference; pacing from
roblox-animation/references/r6-force.md. 2026-12-02.
