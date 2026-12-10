--!strict
-- JuiceMath.spec - copy to tests/JuiceMath.spec.luau. Two kinds of test:
--   1. the maths holds at its edges (overlapping hit-stop, trauma floor, recoil drift, accessibility);
--   2. the SHIPPED FeelConfig still matches the design (hit-stop 60-120 ms per r6-force.md,
--      never over 150 ms), so a feel retune that breaks it fails here in a second.
-- Ideas ported from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), game-feel.

local JuiceMath = require("../src/shared/Core/JuiceMath")
local FeelConfig = require("../src/shared/Config/FeelConfig")

local function near(actual: number, expected: number, tolerance: number, label: string)
	assert(math.abs(actual - expected) <= tolerance, `{label}: expected ~{expected}, got {actual}`)
end

return {
	["a longer hit 30 ms into a short freeze extends it to the longer end"] = function()
		-- The verification the source names: two hits 30 ms apart, the freeze ends after the longer.
		local s = JuiceMath.hitStopRequest(nil, 0, 0.06, 0.2)
		s = JuiceMath.hitStopRequest(s, 0.03, 0.12, 0.2)
		assert(s, "state")
		near(s.endsAt, 0.15, 1e-9, "ends")
		assert(s.startedAt == 0, "one chain, one start")
	end,

	["a shorter hit never cuts a running freeze short"] = function()
		local s = JuiceMath.hitStopRequest(nil, 0, 0.12, 0.2)
		s = JuiceMath.hitStopRequest(s, 0.03, 0.06, 0.2)
		assert(s and s.endsAt == 0.12, "the 120 ms freeze still ends at 120 ms")
	end,

	["a flurry of hits cannot freeze past the chain cap"] = function()
		local s: JuiceMath.HitStop? = nil
		for i = 0, 20 do
			s = JuiceMath.hitStopRequest(s, i * 0.05, 0.12, 0.2)
		end
		assert(s, "state")
		-- At t = 0.2 the chain ended, so later hits started fresh chains; none outlives its cap.
		assert(s.endsAt - s.startedAt <= 0.2 + 1e-9, `chain of {s.endsAt - s.startedAt}s`)
	end,

	["a hit after the freeze ended starts a new freeze, and zero or NaN changes nothing"] = function()
		local s = JuiceMath.hitStopRequest(nil, 0, 0.065, 0.2)
		assert(not JuiceMath.hitStopActive(s, 0.07), "over at 70 ms")
		local fresh = JuiceMath.hitStopRequest(s, 0.5, 0.065, 0.2)
		assert(fresh and fresh.startedAt == 0.5, "fresh chain")
		assert(JuiceMath.hitStopRequest(fresh, 0.51, 0, 0.2) == fresh, "zero ignored")
		assert(JuiceMath.hitStopRequest(fresh, 0.51, 0 / 0, 0.2) == fresh, "NaN ignored")
	end,

	["trauma is clamped, decays to exactly zero, and shake is trauma squared"] = function()
		assert(JuiceMath.addTrauma(0.9, 0.8) == 1, "cap at 1")
		assert(JuiceMath.addTrauma(0.5, 0 / 0) == 0.5, "NaN ignored")
		local t = 1
		for _ = 1, 60 do
			t = JuiceMath.decayTrauma(t, 1 / 60, 1.2)
		end
		assert(t == 0, `full trauma gone within 1 s at 1.2/s, left {t}`)
		local peak = 0
		local half = 0
		for i = 0, 300 do
			local p = JuiceMath.shake(1, i / 300, 1, 1, 1, 1, 2, 30)
			local q = JuiceMath.shake(0.5, i / 300, 1, 1, 1, 1, 2, 30)
			peak = math.max(peak, math.abs(p))
			half = math.max(half, math.abs(q))
		end
		near(half / peak, 0.25, 1e-9, "half trauma = quarter shake")
	end,

	["shake off or reduce motion means no camera motion at full trauma"] = function()
		local off = JuiceMath.options(0, true, false)
		local p, y, r = JuiceMath.shake(1, 0.37, off.shake, 2, 2, 3, 2, 30)
		assert(p == 0 and y == 0 and r == 0, "shake 0 honoured")
		local reduce = JuiceMath.options(1, true, true)
		assert(reduce.shake == 0 and reduce.motion == 0, "reduce motion kills shake and FOV punch")
		local junk = JuiceMath.options("lots", nil, "yes")
		assert(junk.shake == 1 and junk.flashes and junk.motion == 1, "garbage falls back to defaults")
		assert(JuiceMath.options(5, false, nil).shake == 1, "clamped")
		assert(not JuiceMath.options(1, false, nil).flashes, "flashes off honoured")
	end,

	["FOV punch is zero before and after, and peaks at the end of the attack"] = function()
		assert(JuiceMath.fovPunch(-0.01, 6, 0.04, 0.25) == 0)
		assert(JuiceMath.fovPunch(0.29, 6, 0.04, 0.25) == 0)
		near(JuiceMath.fovPunch(0.04, 6, 0.04, 0.25), 6, 1e-9, "peak")
		assert(JuiceMath.fovPunch(0.2, 6, 0.04, 0.25) < 6, "on the way back")
	end,

	["no more than three flashes in any second"] = function()
		local recent: { number } = {}
		local played = 0
		for i = 0, 9 do
			local now = i * 0.1
			local ok, kept = JuiceMath.flashAllowed(recent, now, 3)
			recent = kept
			if ok then
				table.insert(recent, now)
				played += 1
			end
		end
		assert(played == 3, `10 requests in 0.9 s played {played}`)
	end,

	["recoil comes back to exactly zero at any frame rate"] = function()
		local function settle(fps: number): number
			local off = 0
			for shot = 1, 5 do
				off += 2 -- five kicks of 2 degrees, 0.1 s apart
				for _ = 1, math.floor(fps * 0.1) do
					off = JuiceMath.recoilStep(off, 1 / fps, 14, 0.001)
				end
				assert(off > 0, `shot {shot} still kicked mid-burst`)
			end
			for _ = 1, fps * 2 do
				off = JuiceMath.recoilStep(off, 1 / fps, 14, 0.001)
			end
			return off
		end
		assert(settle(30) == 0 and settle(144) == 0, "no residual pitch = no drift")
		-- Same elapsed time, same offset, whatever the frame rate.
		local a, b = 4, 4
		for _ = 1, 30 do
			a = JuiceMath.recoilStep(a, 1 / 30, 14, 0)
		end
		for _ = 1, 144 do
			b = JuiceMath.recoilStep(b, 1 / 144, 14, 0)
		end
		near(a, b, 1e-9, "frame-rate independent")
	end,

	["exponential smoothing covers the same ground at 30 and 144 fps"] = function()
		local function run(fps: number): number
			local x = 0
			for _ = 1, fps do
				x += (100 - x) * JuiceMath.expAlpha(8, 1 / fps)
			end
			return x
		end
		near(run(30), run(144), 1e-6, "after one second")
	end,

	["the stick deadzone is radial and starts at zero at its edge"] = function()
		local x, y = JuiceMath.radialDeadzone(0.15, 0.1, 0.2)
		assert(x == 0 and y == 0, "inside")
		local dx, dy = JuiceMath.radialDeadzone(0.6, 0.6, 0.2)
		near(dx, dy, 1e-12, "a diagonal stays diagonal")
		local ex = JuiceMath.radialDeadzone(0.2 + 1e-9, 0, 0.2)
		assert(ex < 1e-6, "no jump at the edge")
		local fx = JuiceMath.radialDeadzone(1.2, 0, 0.2)
		assert(fx == 1, "capped at 1")
	end,

	["lock-on picks the target nearest the crosshair inside the cone"] = function()
		local pick = JuiceMath.pickLockTarget({
			{ angle = 50, distance = 5 }, -- closest, but outside the 35 degree cone
			{ angle = 20, distance = 30 },
			{ angle = 4, distance = 40 }, -- near the crosshair: this one
			{ angle = 1, distance = 200 }, -- out of range
		}, 35, 80)
		assert(pick == 3, `picked {pick}`)
		assert(JuiceMath.pickLockTarget({ { angle = 60, distance = 1 } }, 35, 80) == nil, "nothing valid")
	end,

	["shipped hit-stops sit in the house range and the chain cap holds the heaviest"] = function()
		-- r6-force.md: a string builds from a 60-75 ms jab to a 120 ms finisher; over ~150 ms reads
		-- as lag, not impact.
		local heaviest = 0
		for name, tier in FeelConfig.Tiers do
			assert(tier.HitStop == 0 or (tier.HitStop >= 0.06 and tier.HitStop <= 0.15), `{name}`)
			heaviest = math.max(heaviest, tier.HitStop)
		end
		assert(FeelConfig.HitStop.MaxChain >= heaviest, "the cap must not clip a single heavy hit")
		assert(FeelConfig.Flash.MaxPerSecond <= 3, "WCAG 2.3.1")
	end,
}
