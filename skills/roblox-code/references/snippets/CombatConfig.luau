--!strict
-- CombatConfig - every move's timing contract, as data. Copy to src/shared/Config/CombatConfig.luau.
-- Replicated on purpose: the client plays the anticipation from the same numbers the server
-- validates hits against. Seconds from the moment the move starts:
--   [0, Startup)                     anticipation - no hit can land
--   [Startup, Startup + Active)      active       - the only time a hit is accepted
--   [Startup + Active, total)        recovery     - committed; only a Cancel window gets out
-- Cancel = { From, To, Into }: during [From, To] the move may be cut into one of Into.
-- HitStop is the freeze a landed hit adds (the server shifts this move's clock by it).
-- Pacing from roblox-animation/references/r6-force.md: the hit lands 20-50% through a move,
-- chained M1s start ~0.4 s apart (0.35 s blurs), hit-stop 60-75 ms jab to 120 ms finisher.

return {
	Moves = {
		Jab = {
			Startup = 0.12,
			Active = 0.08,
			Recovery = 0.3,
			Cancel = { From = 0.38, To = 0.5, Into = { "Cross", "Dodge" } },
			HitStop = 0.065,
			Damage = 6,
			Range = 6,
			Knockback = 0,
			Tier = "Medium",
		},
		Cross = {
			Startup = 0.14,
			Active = 0.08,
			Recovery = 0.32,
			Cancel = { From = 0.4, To = 0.54, Into = { "Heavy", "Dodge" } },
			HitStop = 0.075,
			Damage = 7,
			Range = 6,
			Knockback = 0,
			Tier = "Medium",
		},
		Heavy = {
			Startup = 0.3,
			Active = 0.1,
			Recovery = 0.45,
			Cancel = { From = 0.55, To = 0.85, Into = { "Dodge" } },
			HitStop = 0.12,
			Damage = 14,
			Range = 7,
			Knockback = 60,
			Tier = "Heavy",
		},
		Dodge = {
			Startup = 0,
			Active = 0.25, -- the invulnerable window
			Recovery = 0.2,
			HitStop = 0,
			Damage = 0,
			Range = 0,
			Knockback = 0,
			Tier = "Light",
		},
	},
	-- Network jitter allowance on every window edge: Base + PerPing * ping, capped at Max.
	-- NOT a full round trip: the start and the hit claim both travel client -> server, so their
	-- latencies mostly cancel. What is left is jitter. See references/combat-timing.md.
	Allowance = { Base = 0.05, PerPing = 0.5, Max = 0.15 },
	-- Extra studs on Range for the target having moved since the client saw it.
	RangeSlack = 3,
}
