--!strict
-- CombatWindows.spec - copy to tests/CombatWindows.spec.luau. Pins (1) the window edges the
-- server's hit check reads, with the jitter allowance and the hit-stop shift, and (2) the SHIPPED
-- CombatConfig against the pacing in roblox-animation/references/r6-force.md.

local CombatWindows = require("../src/shared/Core/CombatWindows")
local CombatConfig = require("../src/shared/Config/CombatConfig")

local MOVES = CombatConfig.Moves
local JAB = MOVES.Jab

return {
	["every shipped move is a valid contract"] = function()
		for name, move in MOVES do
			local ok, err = CombatWindows.validate(move)
			assert(ok, `{name}: {err}`)
		end
	end,

	["bad data is refused, not run"] = function()
		assert(not CombatWindows.validate({ Startup = 0.1, Active = 0, Recovery = 0.2 }), "no active")
		assert(not CombatWindows.validate({ Startup = 0 / 0, Active = 0.1, Recovery = 0.2 }), "NaN")
		local early = { From = 0.05, To = 0.3, Into = { "Jab" } }
		assert(not CombatWindows.validate({ Startup = 0.1, Active = 0.1, Recovery = 0.2, Cancel = early }))
	end,

	["phases follow the data and the move ends at its total"] = function()
		assert(CombatWindows.phase(JAB, 0) == "anticipation")
		assert(CombatWindows.phase(JAB, JAB.Startup) == "active", "active starts ON the edge")
		assert(CombatWindows.phase(JAB, JAB.Startup + JAB.Active) == "recovery")
		assert(CombatWindows.phase(JAB, CombatWindows.total(JAB)) == "done")
	end,

	["a hit inside the active window is accepted; outside the slack it is refused"] = function()
		local slack = 0.05
		assert(CombatWindows.hitAccepted(JAB, JAB.Startup + 0.01, slack))
		assert(CombatWindows.hitAccepted(JAB, JAB.Startup - 0.04, slack), "early by jitter only")
		local ok, why = CombatWindows.hitAccepted(JAB, 0.01, slack)
		assert(not ok and why == "early", "a hit claimed during anticipation is a cheat or a bug")
		ok, why = CombatWindows.hitAccepted(JAB, JAB.Startup + JAB.Active + 0.2, slack)
		assert(not ok and why == "late", "a hit during recovery is refused")
		assert(not CombatWindows.hitAccepted(JAB, 0 / 0, slack), "NaN time")
	end,

	["a hit-stop shifts the move's clock, so a second target in the same swing still counts"] = function()
		-- Heavy is active 0.30-0.40 s. Its first hit at 0.31 froze the client's animation 120 ms;
		-- the blade reaches a second target at client move time 0.39, which arrives at server
		-- wall time 0.51. Without the shift that is "late" and a legal hit is thrown away.
		local heavy = MOVES.Heavy
		local slack = 0.05
		local naive = CombatWindows.moveTime(0, 0.51, 0)
		assert(not CombatWindows.hitAccepted(heavy, naive, slack), "the naive clock refuses it")
		local shifted = CombatWindows.moveTime(0, 0.51, heavy.HitStop)
		assert(CombatWindows.hitAccepted(heavy, shifted, slack), `refused at move time {shifted}`)
	end,

	["two overlapping hit-stops in one swing freeze the clock once, not twice"] = function()
		local frozen, ends = CombatWindows.addFreeze(0, 0, 0.31, 0.12)
		frozen, ends = CombatWindows.addFreeze(frozen, ends, 0.35, 0.12)
		assert(math.abs(frozen - 0.16) < 1e-9, `union 0.31-0.47 is 0.16 s, got {frozen}`)
		frozen, ends = CombatWindows.addFreeze(frozen, ends, 0.6, 0.065)
		assert(math.abs(frozen - 0.225) < 1e-9, "a separate later freeze adds in full")
		assert(CombatWindows.addFreeze(frozen, ends, 0.7, 0 / 0) == frozen, "NaN ignored")
	end,

	["spam is refused; a listed cancel and a finished move are accepted"] = function()
		local ok, why = CombatWindows.canStart(JAB, 0.1, "Jab", 0.05)
		assert(not ok and why == "busy", "jab spam at 0.1 s")
		ok, why = CombatWindows.canStart(JAB, JAB.Cancel.From, "Cross", 0.05)
		assert(ok and why == "cancel")
		ok, why = CombatWindows.canStart(JAB, 0.3, "Heavy", 0.05)
		assert(not ok, "Heavy only after the jab ends")
		ok, why = CombatWindows.canStart(JAB, CombatWindows.total(JAB), "Heavy", 0.05)
		assert(ok and why == "done")
		assert(CombatWindows.canStart(nil, 0, "Jab", 0), "idle")
	end,

	["the allowance is jitter-sized and capped, and a bad ping cannot widen it"] = function()
		local cfg = CombatConfig.Allowance
		assert(CombatWindows.allowance(cfg, 0.05) == cfg.Base + cfg.PerPing * 0.05)
		assert(CombatWindows.allowance(cfg, 2) == cfg.Max, "a 2 s ping gets the cap, not 2 s")
		assert(CombatWindows.allowance(cfg, 0 / 0) == cfg.Base, "NaN ping")
		assert(CombatWindows.allowance(cfg, -1) == cfg.Base, "negative ping")
		assert(cfg.Max <= 0.2, "a wider window is a free hit for anyone who lags on purpose")
	end,

	["playback speed spans the clip over the move, and an unloaded clip plays at 1"] = function()
		local total = CombatWindows.total(JAB)
		assert(math.abs(CombatWindows.playbackSpeed(total * 2, JAB) - 2) < 1e-9)
		assert(CombatWindows.playbackSpeed(0, JAB) == 1, "Length is 0 until loaded")
	end,

	["shipped attacks land 20-50% through, chain >= 0.35 s apart, freeze 60-120 ms"] = function()
		for name, move in MOVES do
			if move.Damage > 0 then
				local total = CombatWindows.total(move)
				local hitAt = (move.Startup + move.Active / 2) / total
				assert(hitAt >= 0.2 and hitAt <= 0.5, `{name} hits {hitAt * 100}% through`)
				assert(move.HitStop >= 0.06 and move.HitStop <= 0.12, `{name} hit-stop {move.HitStop}`)
				local c = move.Cancel
				if c then
					for _, into in c.Into do
						if MOVES[into].Damage > 0 then
							assert(c.From >= 0.35, `{name} -> {into} at {c.From}s blurs together`)
						end
					end
				end
			end
		end
	end,
}
