-- R6 showcase: run x2 -> plant -> tucked front flip -> land/absorb -> guard -> jab -> cross ->
-- head-high right roundhouse -> rechamber -> guard. Orthodox (left lead). Facing -Z.
-- Joint names follow r6_joint.py: RootJoint/Neck pitch(+bow) lean(+top left) turn(+face left) pos;
-- limbs swing(+forward) spread(+out) twist pos (torso axes: +X right, +Y up, -Z forward).
local RJ, N, LS, RS, LH, RH = "RootJoint", "Neck", "Left Shoulder", "Right Shoulder", "Left Hip", "Right Hip"

local function copy(p) local r = {} for k, v in p do r[k] = table.clone(v) end return r end
local function merge(a, b)
	local r = copy(a)
	for k, v in b do
		r[k] = r[k] and table.clone(r[k]) or {}
		for kk, vv in v do r[k][kk] = vv end
	end
	return r
end
local function post(p) -- after the flip the torso pitch lives one turn on
	local r = copy(p)
	r[RJ].pitch = (r[RJ].pitch or 0) + 360
	return r
end
local SWAP = { [LS] = RS, [RS] = LS, [LH] = RH, [RH] = LH }
local function mirror(p)
	local r = {}
	for k, v in p do
		local e = table.clone(v)
		if e.turn then e.turn = -e.turn end
		if e.lean then e.lean = -e.lean end
		if e.twist then e.twist = -e.twist end
		if e.pos then e.pos = { -e.pos[1], e.pos[2], e.pos[3] } end
		r[SWAP[k] or k] = e
	end
	return r
end

local GUARD = {
	[RJ] = { turn = -20, pitch = 12, pos = { 0, -0.45, 0 } },
	[N] = { turn = 14, pitch = -6 },
	[LS] = { swing = 138, spread = -30, pos = { 0, 0, -0.2 } },
	[RS] = { swing = 150, spread = -55, pos = { -0.1, 0, -0.1 } },
	[LH] = { swing = 20, spread = 3, twist = -8 },
	[RH] = { swing = -40, spread = 3, twist = 20 },
}

local PREPLANT = {
	[RJ] = { pitch = 25, turn = 0, pos = { 0, -0.55, 0 } },
	[N] = { pitch = -15 },
	[LS] = { swing = -25, spread = 6, pos = { 0, 0, 0.2 } },
	[RS] = { swing = -20, spread = 6, pos = { 0, 0, 0.2 } },
	[LH] = { swing = 30, pos = { 0, 0.2, 0 }, ground = 0 },
	[RH] = { swing = -20, ground = 1 },
}
local PLANT = {
	[RJ] = { pitch = 38, turn = 0, pos = { 0, -0.85, 0.1 } },
	[N] = { pitch = -24 },
	[LS] = { swing = -70, spread = 8, pos = { 0, 0.1, 0.45 } },
	[RS] = { swing = -70, spread = 8, pos = { 0, 0.1, 0.45 } },
	[LH] = { swing = 22, ground = 1, hips = 1 },
	[RH] = { swing = 0, ground = 1, hips = 1 },
}
local JUMP = {
	[RJ] = { pitch = 4, pos = { 0, 0.1, 0 } },
	[N] = { pitch = 0 },
	[LS] = { swing = 170, spread = 15, pos = { 0, 0.35, 0 } },
	[RS] = { swing = 170, spread = 15, pos = { 0, 0.35, 0 } },
	[LH] = { swing = -12, ground = 0, hips = 1 },
	[RH] = { swing = -18, ground = 0, hips = 1 },
}
local function tuck(pitch)
	return {
		[RJ] = { pitch = pitch, pos = { 0, 0, 0 } },
		[N] = { pitch = 30 },
		[LS] = { swing = 70, spread = -15, pos = { 0, -0.2, -0.2 } },
		[RS] = { swing = 70, spread = -15, pos = { 0, -0.2, -0.2 } },
		[LH] = { swing = 95, spread = 5, pos = { 0, 0.95, 0 }, ground = 0, hips = 1 },
		[RH] = { swing = 95, spread = 5, pos = { 0, 0.95, 0 }, ground = 0, hips = 1 },
	}
end
local OPEN = {
	[RJ] = { pitch = 345, pos = { 0, -0.2, 0 } },
	[N] = { pitch = 0 },
	[LS] = { swing = 120, spread = 45 },
	[RS] = { swing = 120, spread = 45 },
	[LH] = { swing = 40, pos = { 0, 0.4, 0 }, ground = 0, hips = 1 },
	[RH] = { swing = 10, pos = { 0, 0.3, 0 }, ground = 0, hips = 1 },
}
local LAND = {
	[RJ] = { pitch = 360 + 28, turn = -5, pos = { 0, -0.75, 0 } },
	[N] = { pitch = -22 },
	[LS] = { swing = 85, spread = 35, pos = { 0, 0, -0.2 } },
	[RS] = { swing = 85, spread = 35, pos = { 0, 0, -0.2 } },
	[LH] = { swing = 32, ground = 1, hips = 0.7 },
	[RH] = { swing = -30, ground = 1, hips = 0.7 },
}
local ABSORB = {
	[RJ] = { pitch = 360 + 36, turn = -10, pos = { 0, -1.0, 0 } },
	[N] = { pitch = -26, turn = 6 },
	[LS] = { swing = 70, spread = 20, pos = { 0, -0.1, -0.25 } },
	[RS] = { swing = 60, spread = 25, pos = { 0, -0.1, -0.15 } },
	[LH] = { swing = 30, ground = 1 },
	[RH] = { swing = -48, ground = 1 },
}

-- combo (all post-flip)
local G = post(GUARD)
local JAB_LOAD = merge(G, { [RJ] = { turn = -12, pitch = 360 + 8, pos = { 0, -0.52, 0.12 } }, [LS] = { swing = 128, spread = -22, pos = { 0, 0, 0.12 } } })
local JAB_HANG = merge(JAB_LOAD, { [RJ] = { turn = -10, pitch = 360 + 7, pos = { 0, -0.54, 0.15 } }, [LS] = { swing = 126, spread = -22, pos = { 0, 0, 0.18 } } })
local JAB_HIT = merge(G, {
	[RJ] = { turn = -55, pitch = 360 + 22, pos = { 0, -0.45, -0.5 } },
	[N] = { turn = 30, pitch = -14 },
	[LS] = { swing = 122, spread = -8, pos = { 0, 0, -0.8 } },
	[RS] = { swing = 152, spread = -58, pos = { -0.12, 0, 0.02 } },
	[LH] = { swing = 30, spread = 3, twist = -8 },
	[RH] = { swing = -48, spread = 3, twist = 20 },
})
local JAB_HOLD = merge(JAB_HIT, { [RJ] = { turn = -57, pitch = 360 + 23, pos = { 0, -0.46, -0.52 } }, [LS] = { swing = 122, spread = -8, pos = { 0, 0, -0.86 } } })
local CROSS_LOAD = merge(JAB_HIT, {
	[RJ] = { turn = -42, pitch = 360 + 14, pos = { 0, -0.52, -0.35 } },
	[N] = { turn = 22, pitch = -10 },
	[LS] = { swing = 138, spread = -30, pos = { 0, 0, -0.2 } },
	[RS] = { swing = 132, spread = -40, pos = { 0, 0, 0.25 } },
})
local CROSS_HANG = merge(CROSS_LOAD, { [RJ] = { turn = -44, pitch = 360 + 13, pos = { 0, -0.54, -0.33 } }, [RS] = { swing = 130, spread = -40, pos = { 0, 0, 0.3 } } })
local CROSS_HIT = merge(G, {
	[RJ] = { turn = 42, pitch = 360 + 24, pos = { 0, -0.42, -0.55 } },
	[N] = { turn = -24, pitch = -14 },
	[RS] = { swing = 122, spread = -12, pos = { -0.1, 0, -0.9 } },
	[LS] = { swing = 152, spread = -58, pos = { 0.12, 0, 0.02 } },
	[LH] = { swing = 32, spread = 3, twist = -8, hips = 0.4 },
	[RH] = { swing = -38, spread = 3, twist = 35, hips = 0.4 },
})
local CROSS_HOLD = merge(CROSS_HIT, { [RS] = { swing = 122, spread = -12, pos = { -0.1, 0, -0.95 } }, [RJ] = { turn = 44, pitch = 360 + 24, pos = { 0, -0.43, -0.56 } } })
local KICK_CHAMBER = {
	[RJ] = { turn = 70, lean = 12, pitch = 360 + 2, pos = { 0, -0.25, -0.3 } },
	[N] = { turn = -48, lean = -10, pitch = -6 },
	[LS] = { swing = 135, spread = -30, pos = { 0, 0, -0.2 } },
	[RS] = { swing = 30, spread = 45, pos = { 0, 0, 0.3 } },
	[LH] = { swing = 0, twist = -45, ground = 1, hips = 1 },
	[RH] = { swing = 55, spread = 45, pos = { 0, 0.75, 0 }, ground = 0, hips = 1 },
}
local KICK_HIT = {
	[RJ] = { turn = 98, lean = 38, pitch = 360 - 4, pos = { 0, -0.15, -0.2 } },
	[N] = { turn = -75, lean = -26, pitch = 0 },
	[LS] = { swing = 128, spread = -25, pos = { 0, 0, -0.15 } },
	[RS] = { swing = -35, spread = 55, pos = { 0, 0, 0.45 } },
	[LH] = { swing = -4, twist = -70, ground = 1, hips = 1 },
	[RH] = { swing = 8, spread = 105, pos = { 0.5, 0.2, 0 }, ground = 0, hips = 1 },
}
local KICK_HOLD = merge(KICK_HIT, { [RH] = { swing = 8, spread = 107, pos = { 0.5, 0.2, 0 }, ground = 0, hips = 1 } })
local RECHAMBER = merge(KICK_CHAMBER, {
	[RJ] = { turn = 65, lean = 10, pitch = 360 + 6, pos = { 0, -0.3, -0.2 } },
	[N] = { turn = -45, lean = -8, pitch = -6 },
	[RH] = { swing = 50, spread = 40, pos = { 0, 0.75, 0 }, ground = 0, hips = 1 },
	[RS] = { swing = 20, spread = 30, pos = { 0, 0, 0.2 } },
})
local PLANT2 = merge(G, { [RJ] = { turn = -12, pitch = 360 + 16, pos = { 0, -0.6, 0 } } })
local BREATHE = merge(G, { [RJ] = { turn = -20, pitch = 360 + 13, pos = { 0, -0.47, 0 } }, [LS] = { swing = 138, spread = -30, pos = { 0, 0, -0.25 } } })

local function K(t, pose, ease) return { t = t, ease = ease, j = pose } end
local keys = {
	K(0.860, PREPLANT, "out"), K(0.950, PLANT, "linear"), K(1.060, JUMP, "linear"),
	K(1.170, tuck(70), "linear"), K(1.290, tuck(190), "linear"), K(1.400, tuck(300), "linear"),
	K(1.500, OPEN, "in"), K(1.580, LAND, "out"), K(1.700, ABSORB, "smooth"),
	K(1.980, G, "auto"), K(2.080, merge(G, { [RJ] = { turn = -20, pitch = 360 + 13, pos = { 0, -0.47, 0 } } }), "smooth"),
	K(2.140, JAB_LOAD, "smooth"), K(2.200, JAB_HANG, "in"), K(2.250, JAB_HIT, "settle"), K(2.380, JAB_HOLD, "snap"),
	K(2.440, CROSS_LOAD, "smooth"), K(2.490, CROSS_HANG, "in"), K(2.540, CROSS_HIT, "settle"), K(2.670, CROSS_HOLD, "smooth"),
	K(2.800, KICK_CHAMBER, "in"), K(2.890, KICK_HIT, "settle"), K(2.980, KICK_HOLD, "smooth"),
	K(3.080, RECHAMBER, "smooth"), K(3.220, PLANT2, "settle"), K(3.450, G, "smooth"), K(3.900, BREATHE, "smooth"),
}

-- Run cycle generator v5 (2026-12-02). Gait research (locomotion.md) + frame-by-frame numbers from
-- seven hand-keyed free Creator Store R6 runs, measured on the real rig: the R6 look is
-- the rear leg FLUNG UP behind (to ~-80 from the torso, foot ~1.2 studs up), a big arm pump (~+130
-- forward to ~-50 back), the planted leg riding up 0.3-0.5 and sitting 0.5+ forward under the
-- leaning torso, arms dropped out of the shoulder, feet converging, torso pitched 20-30.
-- Step 0.30 s; contacts at OFF + k*STEP (k even = left) so the right foot lands as the plant starts.
local function runKeys()
	local out = {}
	local T0, T1, STEP, OFF = -0.4, 0.80, 0.30, -0.06
	local function add(t, jn, e) if t >= T0 and t <= T1 then table.insert(out, { t = t, ease = "auto", j = { [jn] = e } }) end end
	-- phase, torso y, pitch, side lean (x stance side), turn (x stance side)
	local TOR = { { 0, -0.10, 24, 3, 12 }, { 0.05, -0.28, 27, 5, 7 }, { 0.10, -0.18, 26, 4, -2 }, { 0.15, -0.06, 24, 2, -10 }, { 0.21, 0.04, 23, 0, -14 }, { 0.30, -0.10, 24, -3, -12 } }
	local function kOf(t) return math.floor((t - OFF) / STEP + 1e-6) end
	local function side(k) return (k % 2 == 0) and 1 or -1 end
	local function asym(s) return s == 1 and 1 or 0.88 end
	local function torso(t)
		local k = kOf(t)
		local c = OFF + k * STEP
		local s, u = side(k), t - c
		for i = 1, #TOR - 1 do
			local a, b = TOR[i], TOR[i + 1]
			if u <= b[1] + 1e-9 then
				local w = (u - a[1]) / (b[1] - a[1])
				local function L(n) return a[n] + (b[n] - a[n]) * w end
				return L(4) * s, L(5) * s * asym(s), s
			end
		end
		return 0, 0, s
	end
	for k = -2, 3 do
		local c, s = OFF + k * STEP, side(k)
		for i = 1, #TOR - 1 do
			local p = TOR[i]
			local t = c + p[1]
			add(t, "RootJoint", { pitch = p[3], lean = p[4] * s, turn = p[5] * s * asym(s), pos = { -0.015 * p[4] * s, p[2], -0.15 } })
			add(t + 0.03, "Neck", { pitch = -p[3] + 7, lean = -0.7 * p[4] * s, turn = -0.8 * p[5] * s * asym(s) })
		end
	end
	-- phase from this leg's contact, swing, slide up, grounded
	local LEG = { { 0.00, 40, 0.25, 1 }, { 0.04, 18, 0.35, 1 }, { 0.075, -5, 0.25, 1 }, { 0.12, -36, 0.05, 1 }, { 0.165, -61, 0, 0 }, { 0.22, -82, 0, 0 }, { 0.28, -80, 0.05, 0 }, { 0.33, -55, 0.2, 0 }, { 0.38, -15, 0.5, 0 }, { 0.43, 25, 0.6, 0 }, { 0.48, 50, 0.45, 0 }, { 0.54, 46, 0.3, 0 } }
	for _, leg in { { "Left Hip", 0, 1 }, { "Right Hip", 1, 1.05 } } do
		for k = -2 + leg[2], 3, 2 do
			local c = OFF + k * STEP
			for _, p in LEG do
				local t = c + p[1]
				local lean, turn, st = torso(t)
				local spread = p[4] == 1 and -4 or 3
				add(t, leg[1], { swing = p[2] * leg[3], spread = spread, pos = { 0, p[3], -0.45 - 0.004 * math.max(p[2], 0) }, ground = p[4], hips = 0.6, pturn = -1.1 * turn, plean = -0.6 * lean - 3 * st })
			end
		end
	end
	-- arms: an arm is forward when its own leg is flung back; 0.02 s behind the legs
	for _, arm in { { "Left Shoulder", 0, 125, -45 }, { "Right Shoulder", 1, 130, -50 } } do
		for k = -2 + arm[2], 3, 2 do
			local c = OFF + k * STEP
			if c + 0.24 <= 0.74 then add(c + 0.24, arm[1], { swing = arm[3], spread = -14, pos = { 0, -0.25, -0.2 } }) end
			add(c + 0.54, arm[1], { swing = arm[4], spread = 6, pos = { 0, -0.3, 0.15 } })
		end
	end
	return out
end
for _, k in runKeys() do table.insert(keys, k) end
table.sort(keys, function(a, b) return a.t < b.t end)

-- root travel (HumanoidRootPart, driven by the player script from track.TimePosition)
local ZK = { { 0, 0 }, { 0.86, -19.0 }, { 0.95, -20.6 }, { 1.06, -21.8 }, { 1.58, -28.2 }, { 1.75, -29.0 }, { 2.08, -29.2 }, { 2.25, -29.6 }, { 2.54, -30.0 }, { 2.89, -30.1 }, { 3.22, -30.0 }, { 3.9, -30.0 } }
local function zAt(t)
	if t <= 0 then return 0 end
	for i = 1, #ZK - 1 do
		local a, b = ZK[i], ZK[i + 1]
		if t <= b[1] then
			local u = (t - a[1]) / (b[1] - a[1])
			return a[2] + (b[2] - a[2]) * u
		end
	end
	return ZK[#ZK][2]
end
local T0, T1, H = 1.06, 1.58, 5.0
local function root(t)
	local y = 0
	if t > T0 and t < T1 then local u = (t - T0) / (T1 - T0); y = 4 * H * u * (1 - u) end
	return CFrame.new(0, y, zAt(t))
end

return {
	name = "R6Showcase",
	duration = 3.9,
	tension = 0.25,
	keys = keys,
	markers = { { "Go", 1.06 }, { "Land", 1.58 }, { "Hit", 2.25, "Left Arm" }, { "Hit", 2.54, "Right Arm" }, { "Hit", 2.89, "Right Leg" } },
	root = root,
}
