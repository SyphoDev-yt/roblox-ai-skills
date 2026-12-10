-- R6 slide authoring engine (roblox-animation, r6-force.md method). Named angles in r6_joint.py
-- semantics + pos slides, legs on a pelvis (hips = share of the torso's turn), ground = slide the
-- leg vertically so its sole sits on the floor, eases per segment incl. "auto" (monotone cubic
-- through passing keys). Bakes a dense KeyframeSequence, so no >180 deg blend ever reaches Roblox.
local E = {}
local UP = { RootJoint = true, Neck = true }
E.JOINTS = { "RootJoint", "Neck", "Left Shoulder", "Right Shoulder", "Left Hip", "Right Hip" }
E.PART = { RootJoint = "Torso", Neck = "Head", ["Right Shoulder"] = "Right Arm", ["Left Shoulder"] = "Left Arm", ["Right Hip"] = "Right Leg", ["Left Hip"] = "Left Leg" }
E.PARENTPART = { Torso = "HumanoidRootPart", Head = "Torso", ["Right Arm"] = "Torso", ["Left Arm"] = "Torso", ["Right Leg"] = "Torso", ["Left Leg"] = "Torso" }
E.ORDER = { "Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg" }
local C = {
	RootJoint = { CFrame.new(0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0), CFrame.new(0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0) },
	Neck = { CFrame.new(0, 1, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0), CFrame.new(0, -0.5, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0) },
	["Right Shoulder"] = { CFrame.new(1, 0.5, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0), CFrame.new(-0.5, 0.5, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0) },
	["Left Shoulder"] = { CFrame.new(-1, 0.5, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0), CFrame.new(0.5, 0.5, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0) },
	["Right Hip"] = { CFrame.new(1, -1, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0), CFrame.new(0.5, 1, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0) },
	["Left Hip"] = { CFrame.new(-1, -1, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0), CFrame.new(-0.5, 1, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0) },
}
E.C = C
local FLOOR = -3
local CH = {
	up = { "pitch", "lean", "turn", "px", "py", "pz" },
	arm = { "swing", "spread", "twist", "px", "py", "pz" },
	leg = { "swing", "spread", "twist", "px", "py", "pz", "hips", "ground", "pturn", "plean" },
}
local function kind(jn)
	if UP[jn] then return "up" end
	if jn:find("Hip") then return "leg" end
	return "arm"
end
local DEF = { hips = 0.35, ground = 1 }

local function easeF(name, u)
	if name == "linear" then return u end
	if name == "smooth" then return 0.5 - 0.5 * math.cos(math.pi * u) end
	if name == "in" then return u * u * u end
	if name == "out" then return 1 - (1 - u) ^ 3 end
	if name == "snap" then return 1 - (1 - u) ^ 4 end
	if name == "settle" then local s = 1.6; local v = u - 1; return v * v * ((s + 1) * v + s) + 1 end
	if name == "hold" then return 0 end
	return u
end

-- compile: per joint a track of keys that name it; per channel tangents for "auto"
function E.compile(clip)
	local tension = clip.tension or 0.25
	local tracks = {}
	for _, jn in E.JOINTS do
		local chs = CH[kind(jn)]
		local tr = { chs = chs, keys = {} }
		for _, k in clip.keys do
			local e = k.j[jn]
			if e then
				local v = {}
				for _, c in chs do v[c] = e[c] or DEF[c] or 0 end
				if e.pos then v.px, v.py, v.pz = e.pos[1], e.pos[2], e.pos[3] end
				table.insert(tr.keys, { t = k.t, ease = e.ease or k.ease or "auto", v = v })
			end
		end
		local n = #tr.keys
		for i, k in tr.keys do
			k.m = {}
			for _, c in chs do
				local m = 0
				if i > 1 and i < n then
					local a, b = tr.keys[i - 1], tr.keys[i + 1]
					local d0 = (k.v[c] - a.v[c]) / (k.t - a.t)
					local d1 = (b.v[c] - k.v[c]) / (b.t - k.t)
					if d0 * d1 > 0 then m = 2 * d0 * d1 / (d0 + d1) * (1 - tension) end
				end
				k.m[c] = m
			end
		end
		tracks[jn] = tr
	end
	return { clip = clip, tracks = tracks }
end

local function evalTrack(tr, t)
	local ks = tr.keys
	if t <= ks[1].t then return ks[1].v end
	if t >= ks[#ks].t then return ks[#ks].v end
	local i = 1
	while ks[i + 1].t < t do i += 1 end
	local a, b = ks[i], ks[i + 1]
	local h = b.t - a.t
	local u = (t - a.t) / h
	local out = {}
	if a.ease == "auto" then
		local u2, u3 = u * u, u * u * u
		local h00, h10, h01, h11 = 2 * u3 - 3 * u2 + 1, u3 - 2 * u2 + u, -2 * u3 + 3 * u2, u3 - u2
		for _, c in tr.chs do
			out[c] = h00 * a.v[c] + h10 * h * a.m[c] + h01 * b.v[c] + h11 * h * b.m[c]
		end
	else
		local w = easeF(a.ease, u)
		for _, c in tr.chs do out[c] = a.v[c] + (b.v[c] - a.v[c]) * w end
	end
	return out
end

local function W(a, b, c) return CFrame.Angles(0, c, 0) * CFrame.Angles(0, 0, b) * CFrame.Angles(a, 0, 0) end
local function rotFor(jn, s)
	if UP[jn] then return W(math.rad(-s.pitch), math.rad(s.lean), math.rad(s.turn)) end
	local side = C[jn][1].Position.X >= 0 and 1 or -1
	return W(math.rad(s.swing), math.rad(s.spread) * side, math.rad(s.twist))
end
local function semT(jn, s)
	local R0 = C[jn][1].Rotation
	return CFrame.new(R0:VectorToObjectSpace(Vector3.new(s.px, s.py, s.pz))) * (R0:Inverse() * rotFor(jn, s) * R0)
end
local function wrap(a) return (a + 180) % 360 - 180 end
local function lowest(cf, size)
	local low = math.huge
	for _, dx in { -0.5, 0.5 } do for _, dy in { -0.5, 0.5 } do for _, dz in { -0.5, 0.5 } do
		local p = cf * Vector3.new(dx * size.X, dy * size.Y, dz * size.Z)
		if p.Y < low then low = p.Y end
	end end end
	return low
end
E.lowest = lowest

-- returns part -> Transform (Pose.CFrame), plus the semantic values
function E.at(comp, t)
	local S = {}
	for jn, tr in comp.tracks do S[jn] = evalTrack(tr, t) end
	local T = {}
	local sr = S.RootJoint
	T.Torso = semT("RootJoint", sr)
	local torsoCF = CFrame.new(sr.px, sr.py, sr.pz) * rotFor("RootJoint", sr)
	T.Head = semT("Neck", S.Neck)
	T["Left Arm"] = semT("Left Shoulder", S["Left Shoulder"])
	T["Right Arm"] = semT("Right Shoulder", S["Right Shoulder"])
	for _, jn in { "Left Hip", "Right Hip" } do
		local sl = S[jn]
		local h = sl.hips
		local pelvis = CFrame.new(sr.px, sr.py, sr.pz) * W(math.rad(-wrap(sr.pitch) * h), math.rad(wrap(sr.lean) * h + sl.plean), math.rad(wrap(sr.turn) * h + sl.pturn))
		local c0, c1 = C[jn][1], C[jn][2]
		local legCF = pelvis * c0 * semT(jn, sl) * c1:Inverse()
		if sl.ground > 0.001 then
			local low = lowest(legCF, Vector3.new(1, 2, 1))
			legCF = CFrame.new(0, sl.ground * (FLOOR - low), 0) * legCF
		end
		-- never through the floor, whatever the ground weight (lifting-off / landing frames sank up to
		-- 0.39 studs before this; seen on 2026-12-02)
		local low2 = lowest(legCF, Vector3.new(1, 2, 1))
		if low2 < FLOOR then legCF = CFrame.new(0, FLOOR - low2, 0) * legCF end
		T[E.PART[jn]] = c0:Inverse() * torsoCF:Inverse() * legCF * c1
	end
	return T, S
end

local JOINT_OF = { Torso = "RootJoint", Head = "Neck", ["Left Arm"] = "Left Shoulder", ["Right Arm"] = "Right Shoulder", ["Left Leg"] = "Left Hip", ["Right Leg"] = "Right Hip" }
E.JOINT_OF = JOINT_OF
function E.world(base, T)
	local w = { HumanoidRootPart = base }
	for _, part in E.ORDER do
		local c = C[JOINT_OF[part]]
		w[part] = w[E.PARENTPART[part]] * c[1] * T[part] * c[2]:Inverse()
	end
	return w
end

-- bake any time range as a KeyframeSequence (60 fps Linear poses); E.bake adds the clip's markers
function E.bakeRange(comp, name, t0, t1, fps, loop)
	local ks = Instance.new("KeyframeSequence")
	ks.Name = name; ks.Loop = loop or false; ks.Priority = Enum.AnimationPriority.Action
	local n = math.floor((t1 - t0) * fps + 0.5)
	local byFrame = {}
	for f = 0, n do
		local T = E.at(comp, t0 + f / fps)
		local kf = Instance.new("Keyframe"); kf.Time = f / fps
		local hrp = Instance.new("Pose"); hrp.Name = "HumanoidRootPart"; hrp.Weight = 0; hrp.Parent = kf
		local poses = { HumanoidRootPart = hrp }
		for _, part in E.ORDER do
			local p = Instance.new("Pose"); p.Name = part; p.CFrame = T[part]; p.EasingStyle = Enum.PoseEasingStyle.Linear; p.Weight = 1
			p.Parent = poses[E.PARENTPART[part]]; poses[part] = p
		end
		kf.Parent = ks; byFrame[f] = kf
	end
	return ks, byFrame
end

function E.bake(comp, fps)
	fps = fps or 60
	local clip = comp.clip
	local ks, byFrame = E.bakeRange(comp, clip.name, 0, clip.duration, fps, false)
	for _, m in clip.markers or {} do
		local f = math.floor(m[2] * fps + 0.5)
		local mk = Instance.new("KeyframeMarker"); mk.Name = m[1]; mk.Value = m[3] or ""
		byFrame[f]:AddMarker(mk)
	end
	return ks
end

-- numbers: slides, crossed legs, feet, pops, reach at hits
function E.check(comp, fps)
	fps = fps or 60
	local clip = comp.clip
	local n = math.floor(clip.duration * fps + 0.5)
	local maxSlide = { ["Left Arm"] = { 0, 0 }, ["Right Arm"] = { 0, 0 }, ["Left Leg"] = { 0, 0 }, ["Right Leg"] = { 0, 0 }, Head = { 0, 0 } }
	local cross, pops, prev = {}, {}, nil
	for f = 0, n do
		local t = f / fps
		local T, S = E.at(comp, t)
		for part, mx in maxSlide do
			local m = T[part].Position.Magnitude
			if m > mx[1] then mx[1], mx[2] = m, t end
		end
		local w = E.world(CFrame.new(), T)
		local gl, gr = S["Left Hip"].ground, S["Right Hip"].ground
		if gl > 0.5 and gr > 0.5 then
			local a, b = w["Left Leg"].Position, w["Right Leg"].Position
			local d = Vector3.new(a.X - b.X, 0, a.Z - b.Z).Magnitude
			if d < 0.75 then table.insert(cross, string.format("%.2f:%.2f", t, d)) end
		end
		if prev then
			for _, part in E.ORDER do
				local _, ang = (prev[part]:Inverse() * w[part]).Rotation:ToAxisAngle()
				local mv = (prev[part].Position - w[part].Position).Magnitude
				if math.deg(ang) > 30 then table.insert(pops, string.format("%s@%.2f %.0fdeg", part, t, math.deg(ang))) end
			end
		end
		prev = w
	end
	local out = {}
	for part, mx in maxSlide do table.insert(out, string.format("slide %s max %.2f @%.2f", part, mx[1], mx[2])) end
	do
		local below, deepest = 0, 0
		for f = 0, n do
			local w = E.world(CFrame.new(), (E.at(comp, f / fps)))
			for _, part in { "Left Leg", "Right Leg" } do
				local l = lowest(w[part], Vector3.new(1, 2, 1))
				if l < FLOOR - 0.01 then below += 1; deepest = math.max(deepest, FLOOR - l) end
			end
		end
		table.insert(out, string.format("legs below the floor: %d leg-frames, deepest %.2f", below, deepest))
	end
	table.insert(out, "legs too close (both grounded): " .. (#cross > 0 and table.concat(cross, " ", 1, math.min(#cross, 8)) .. " (" .. #cross .. " frames)" or "none"))
	table.insert(out, "per-frame turns >30deg: " .. (#pops > 0 and table.concat(pops, " ", 1, math.min(#pops, 10)) .. " (" .. #pops .. ")" or "none"))
	for _, m in clip.markers or {} do
		if m[1] == "Hit" then
			local T = E.at(comp, m[2])
			local w = E.world(CFrame.new(), T)
			local limb = m[3]
			local tip = (w[limb] * CFrame.new(0, -1, 0)).Position
			local look = w.Torso.LookVector
			local yaw = math.deg(math.atan2(-look.X, -look.Z))
			table.insert(out, string.format("Hit %s @%.2f: forward %.2f, height %.2f, torso yaw %.0f", limb, m[2], -tip.Z, tip.Y, yaw))
		end
	end
	return table.concat(out, "\n")
end

return E
