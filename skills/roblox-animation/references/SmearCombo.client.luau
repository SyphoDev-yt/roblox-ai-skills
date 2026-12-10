-- M1 / M2 combos with smear frames, on the block dummy or the player's avatar (R6).
--   M1 (left click)  : a four-hit string  jab -> cross -> body hook -> front kick
--   M2 (right click) : a heavy            uppercut (from idle or after 1 M1), roundhouse kick (after 2 or 3 M1s)
-- Thrusting hits (jab, cross, hook, front kick) get a STREAK on the in-between frame: the limb stretched along itself.
-- Sweeping hits (uppercut, roundhouse) get GHOSTS + an ARC: the limb caught at three moments of its swing.
-- The frame after every hit has TEETH trailing behind the limbs that moved.
--   workspace attributes: SmearRig = "block" | "avatar";  SmearDemo = true plays a set of combos on a loop;
--                         SmearSlow = 4 plays at quarter speed (for recording)
--                         SmearInk = outline thickness in studs (default 0.04); 0 = no outline anywhere
-- Timing rules (see SmearRun.client.luau): 30 fps stepped poses, the SCRIPT scrubs the track, the pose is set first
-- and the drawings one render frame later.
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local KSP = game:GetService("KeyframeSequenceProvider")
local Players = game:GetService("Players")
local SmearFX = require(game.ReplicatedStorage:WaitForChild("_SmearTest"):WaitForChild("SmearFX"))

local which = workspace:GetAttribute("SmearRig") or "block"
local ORIGIN = Vector3.new(which == "avatar" and 40 or 0, 400, 0)
local WHITE, GREY = Color3.fromRGB(245, 246, 250), Color3.fromRGB(153, 158, 171)
local FPS = 30
local INK = workspace:GetAttribute("SmearInk") -- nil = the module's default

local folder = Instance.new("Folder")
folder.Name = "_SmearTest"
folder.Parent = workspace

local function part(name, size, color, parent, transparency)
	local p = Instance.new("Part")
	p.Name, p.Size, p.Color = name, size, color
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.CanCollide, p.Massless = false, true
	p.Transparency = transparency or 0
	p.Parent = parent
	return p
end

local floor = part("Floor", Vector3.new(80, 1, 80), Color3.fromRGB(120, 133, 158), folder)
floor.Anchored = true

local rig
if which == "avatar" then
	rig = workspace:WaitForChild("_SmearRigs"):WaitForChild("Avatar")
else
	rig = Instance.new("Model")
	rig.Name = "Dummy"
	local hrp = part("HumanoidRootPart", Vector3.new(2, 2, 1), GREY, rig, 1)
	hrp.Anchored = true
	hrp.CFrame = CFrame.new(ORIGIN + Vector3.new(0, 3, 0))
	local torso = part("Torso", Vector3.new(2, 2, 1), GREY, rig)
	local head = part("Head", Vector3.new(1.2, 1.2, 1.2), WHITE, rig)
	local function joint(name, p0, p1, c0, c1)
		local m = Instance.new("Motor6D")
		m.Name, m.Part0, m.Part1, m.C0, m.C1 = name, p0, p1, c0, c1
		m.Parent = p0
	end
	joint("RootJoint", hrp, torso, CFrame.new(), CFrame.new())
	joint("Neck", torso, head, CFrame.new(0, 1, 0), CFrame.new(0, -0.6, 0))
	for _, d in { { "Right Arm", 1.5, 0.5 }, { "Left Arm", -1.5, 0.5 }, { "Right Leg", 0.5, -1 }, { "Left Leg", -0.5, -1 } } do
		local isArm = d[1]:find("Arm") ~= nil
		local limb = part(d[1], Vector3.new(1, 2, 1), WHITE, rig)
		joint(d[1], torso, limb, CFrame.new(d[2], d[3], 0), CFrame.new(0, isArm and 0.5 or 1, 0))
		if isArm then
			local sleeve = part("Sleeve", Vector3.new(1.02, 1, 1.02), GREY, limb)
			local w = Instance.new("Weld")
			w.Part0, w.Part1, w.C0 = limb, sleeve, CFrame.new(0, 0.5, 0)
			w.Parent = limb
		end
	end
	local hum = Instance.new("Humanoid")
	hum.RigType = Enum.HumanoidRigType.R6
	hum.Parent = rig
	rig.PrimaryPart = hrp
	rig.Parent = folder
	local hl = Instance.new("Highlight")
	hl.FillTransparency, hl.OutlineColor, hl.OutlineTransparency = 1, Color3.fromRGB(22, 23, 33), 0
	hl.DepthMode = Enum.HighlightDepthMode.Occluded
	hl.Parent = rig
end
local hum = rig:WaitForChild("Humanoid")
local animator = hum:FindFirstChildOfClass("Animator") or Instance.new("Animator", hum)
local hrp = rig:WaitForChild("HumanoidRootPart")
ORIGIN = hrp.Position - Vector3.new(0, 3, 0)
floor.CFrame = CFrame.new(ORIGIN - Vector3.new(0, 0.5, 0))

local motor = {}
for _, m in rig:GetDescendants() do
	if m:IsA("Motor6D") and m.Part1 then
		motor[m.Part1.Name] = m
	end
end

-- ---------------------------------------------------------------- poses
-- Written as in the Blender study (rig_anim.py): lean / roll / yaw of the body, loc = {side, back} studs (back
-- negative = step forward), neck, and per limb {forward, outward, inward} degrees. Converted to Roblox here.
local rad = math.rad
local function E(a, b, c)
	return CFrame.Angles(0, rad(c), 0) * CFrame.Angles(0, 0, rad(b)) * CFrame.Angles(rad(-a), 0, 0)
end
local KEYS = { "rot", "loc", "neck", "rs", "ls", "rh", "lh", "air" }
local function P(t)
	return {
		rot = t.rot or { 0, 0, 0 }, loc = t.loc or { 0, 0 }, neck = t.neck or { 0, 0, 0 },
		rs = t.rs, ls = t.ls, rh = t.rh, lh = t.lh, air = { t.air or 0 },
	}
end
local function blend(a, b, t)
	local o = {}
	for _, k in KEYS do
		o[k] = {}
		for i, x in a[k] do
			o[k][i] = x + (b[k][i] - x) * t
		end
	end
	return o
end
local function add(a, d) -- a pose nudged by d (only the fields given)
	local o = {}
	for _, k in KEYS do
		o[k] = table.clone(a[k])
		if d[k] then
			for i, x in d[k] do
				o[k][i] += x
			end
		end
	end
	return o
end
local function smooth(t)
	return t * t * (3 - 2 * t)
end

local G = P({ rot = { 9, 0, -6 }, neck = { -6, 0, 4 }, rs = { 128, 0, 34 }, ls = { 132, 0, 30 }, rh = { -16, 7, 0 }, lh = { 20, 7, 0 } })
local Gb = add(G, { rs = { -5, 0, 2 }, ls = { 4, 0, -2 }, rot = { 1.5, 0, 2 } })
-- jab (right)
local Wr = add(G, { loc = { 0, 0.10 }, rot = { -2, 0, -9 }, rs = { 8, 0, 4 } })
local J = P({ rot = { 17, 0, 30 }, loc = { 0, -0.38 }, neck = { -10, 0, -24 }, rs = { 97, 0, -30 }, ls = { 126, 0, 40 }, rh = { -30, 7, 0 }, lh = { 30, 7, 0 } })
local J2 = add(J, { loc = { 0, 0.06 }, rs = { 3, 0, 0 }, rot = { -1.5, 0, -3 } })
-- cross (left)
local Wl = add(G, { loc = { 0, 0.08 }, rot = { -1, 0, 12 }, ls = { 8, 0, 4 } })
local C = P({ rot = { 19, 0, -38 }, loc = { 0, -0.42 }, neck = { -10, 0, 30 }, rs = { 126, 0, 42 }, ls = { 98, 0, -30 }, rh = { -26, 7, 0 }, lh = { 28, 7, 0 } })
local C2 = add(C, { loc = { 0, 0.06 }, ls = { 3, 0, 0 }, rot = { -1.5, 0, 3 } })
-- body hook (right, low)
local Wb = add(G, { loc = { 0, 0.12 }, rot = { 3, 0, -12 }, rs = { -22, 0, -10 } })
local U = P({ rot = { 25, 0, 34 }, loc = { 0, -0.45 }, neck = { -20, 0, -26 }, rs = { 74, 0, -34 }, ls = { 128, 0, 42 }, rh = { -36, 7, 0 }, lh = { 36, 7, 0 } })
local U2 = add(U, { loc = { 0, 0.06 }, rs = { 3, 0, 0 }, rot = { -1.5, 0, -3 } })
-- front kick (right leg)
local Kw = P({ rot = { -4, 0, 6 }, loc = { 0, 0.08 }, neck = { 2, 0, -4 }, rs = { 112, 0, 30 }, ls = { 122, 0, 34 }, rh = { 58, 0, 0 }, lh = { -6, 7, 0 } })
local Kw2 = add(Kw, { rh = { 8, 0, 0 }, rot = { -2, 0, 0 } })
local KL = P({ rot = { -17, 0, 12 }, loc = { 0, -0.55 }, neck = { 13, 0, -8 }, rs = { 64, 12, 8 }, ls = { 118, 0, 36 }, rh = { 98, 0, 0 }, lh = { -17, 7, 0 } })
local KL2 = add(KL, { loc = { 0, 0.07 }, rh = { -5, 0, 0 }, rot = { 2, 0, 0 } })
-- uppercut (right, heavy): dip, then the fist scoops up and the body leaves the ground
local Uw = P({ rot = { 30, 0, -24 }, loc = { 0, 0.06 }, neck = { -26, 0, 18 }, rs = { 28, 0, -6 }, ls = { 120, 0, 30 }, rh = { -8, 7, 0 }, lh = { 36, 7, 0 } })
local Uw2 = add(Uw, { rs = { -8, 0, 0 }, rot = { 2, 0, -4 } })
local UL = P({ rot = { -11, 0, 38 }, loc = { 0, -0.32 }, neck = { 14, 0, -30 }, rs = { 170, 0, -22 }, ls = { 100, 0, 40 }, rh = { -22, 7, 0 }, lh = { 18, 7, 0 }, air = 0.5 })
local UL2 = add(UL, { rs = { 4, 0, 0 }, air = { -0.2 } })
-- roundhouse (right leg, heavy): coil away, then the hips whip round and the leg sweeps across
local Rw = P({ rot = { 8, 0, -40 }, loc = { 0, 0.10 }, neck = { -4, 0, 32 }, rs = { 120, 0, 36 }, ls = { 116, 10, 20 }, rh = { -22, 12, 0 }, lh = { 14, 7, 0 } })
local Rw2 = add(Rw, { rot = { 0, 0, -7 } })
local RL = P({ rot = { -9, 0, 100 }, loc = { 0, -0.30 }, neck = { 0, 0, -72 }, rs = { 70, 40, 0 }, ls = { 108, 0, 40 }, rh = { 10, 86, 0 }, lh = { 0, 10, 0 } })
local RL2 = add(RL, { rot = { 0, 0, 14 }, rh = { 0, -6, 0 } })

-- A move: keys = { {frame, pose}, ... } (linear across 1-2 frames, eased across longer gaps), hit = the in-between
-- frame that carries the smear, kind = "streak" | "sweep", limb, cancel = first frame the next input may take over.
local MOVES = {
	idle = { keys = { { 0, G }, { 8, Gb }, { 16, G } }, loop = true },
	jab = { keys = { { 0, G }, { 1, Wr }, { 2, Wr }, { 4, J }, { 6, J2 }, { 10, G } }, hit = 3, kind = "streak", limb = "Right Arm", cancel = 6 },
	cross = { keys = { { 0, G }, { 1, Wl }, { 2, Wl }, { 4, C }, { 6, C2 }, { 10, G } }, hit = 3, kind = "streak", limb = "Left Arm", cancel = 6 },
	hook = { keys = { { 0, G }, { 1, Wb }, { 3, Wb }, { 5, U }, { 7, U2 }, { 11, G } }, hit = 4, kind = "streak", limb = "Right Arm", cancel = 7 },
	kick = { keys = { { 0, G }, { 2, Kw }, { 4, Kw2 }, { 6, KL }, { 9, KL2 }, { 15, G } }, hit = 5, kind = "streak", limb = "Right Leg", cancel = 12 },
	uppercut = { keys = { { 0, G }, { 2, Uw }, { 5, Uw2 }, { 7, UL }, { 10, UL2 }, { 17, G } }, hit = 6, kind = "sweep", limb = "Right Arm", cancel = 14 },
	roundhouse = { keys = { { 0, G }, { 2, Rw }, { 5, Rw2 }, { 7, RL }, { 10, RL2 }, { 18, G } }, hit = 6, kind = "sweep", limb = "Right Leg", cancel = 15 },
}
local ORDER = { "idle", "jab", "cross", "hook", "kick", "uppercut", "roundhouse" }
local M1_STRING = { "jab", "cross", "hook", "kick" }

local function poseAt(move, f)
	local keys = move.keys
	for i = 1, #keys - 1 do
		local f0, f1 = keys[i][1], keys[i + 1][1]
		if f >= f0 and f <= f1 then
			local t = (f - f0) / (f1 - f0)
			return blend(keys[i][2], keys[i + 1][2], (f1 - f0 <= 2) and t or smooth(t))
		end
	end
	return keys[#keys][2]
end

-- each part's CFrame relative to its parent part, for a pose
local LIMB = {
	["Right Arm"] = { key = "rs", sign = 1, at = Vector3.new(1.5, 0.5, 0), off = -0.5 },
	["Left Arm"] = { key = "ls", sign = -1, at = Vector3.new(-1.5, 0.5, 0), off = -0.5 },
	["Right Leg"] = { key = "rh", sign = 1, at = Vector3.new(0.5, -1, 0), off = -1 },
	["Left Leg"] = { key = "lh", sign = -1, at = Vector3.new(-0.5, -1, 0), off = -1 },
}
local function rel(name, p)
	if name == "Torso" then
		return E(p.rot[1], p.rot[2], p.rot[3])
	elseif name == "Head" then
		return CFrame.new(0, 1, 0) * E(p.neck[1], p.neck[2], p.neck[3]) * CFrame.new(0, 0.6, 0)
	end
	local L = LIMB[name]
	local v = p[L.key]
	return CFrame.new(L.at) * E(-v[1], L.sign * v[2], L.sign * v[3]) * CFrame.new(0, L.off, 0)
end
local NAMES = { "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg" }
local ALL = { "Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg" }
local SIZE = { Torso = Vector3.new(2, 2, 1), Head = Vector3.new(1.2, 1.2, 1.2) }
-- world CFrames of every part for a pose, stood on the ground (lowest corner at "air" studs)
local function world(p)
	local out = { Torso = CFrame.new(ORIGIN + Vector3.new(-p.loc[1], 3, p.loc[2])) * rel("Torso", p) }
	for _, n in NAMES do
		out[n] = out.Torso * rel(n, p)
	end
	local low = math.huge
	for n, cf in out do
		local h = (SIZE[n] or Vector3.new(1, 2, 1)) / 2
		for sx = -1, 1, 2 do
			for sy = -1, 1, 2 do
				for sz = -1, 1, 2 do
					low = math.min(low, (cf * Vector3.new(sx * h.X, sy * h.Y, sz * h.Z)).Y)
				end
			end
		end
	end
	local lift = Vector3.new(0, p.air[1] - (low - ORIGIN.Y), 0)
	for n, cf in out do
		out[n] = cf + lift
	end
	return out
end

-- ---------------------------------------------------------------- one track holding every move end to end
-- Constant easing shows the NEXT keyframe's pose, so frame g's pose sits on the keyframe at the END of frame g.
local seq = Instance.new("KeyframeSequence")
seq.Name = "SmearCombos"
seq.Loop = false
seq.Priority = Enum.AnimationPriority.Action
local function keyframe(time, pose)
	local W = world(pose)
	local kf = Instance.new("Keyframe")
	kf.Time = time
	local root = Instance.new("Pose")
	root.Name = "HumanoidRootPart"
	root.Parent = kf
	local function add1(name, parentCF, parentPose)
		local m = motor[name]
		local p = Instance.new("Pose")
		p.Name = name
		p.CFrame = m.C0:Inverse() * parentCF:ToObjectSpace(W[name]) * m.C1
		p.EasingStyle = Enum.PoseEasingStyle.Constant
		p.Parent = parentPose
		return p
	end
	local t = add1("Torso", hrp.CFrame, root)
	for _, n in NAMES do
		add1(n, W.Torso, t)
	end
	kf.Parent = seq
end
local total = 0
for _, name in ORDER do
	local m = MOVES[name]
	m.name = name
	m.length = m.keys[#m.keys][1] -- frames 0 .. length-1 are played; frame `length` is the first frame of what follows
	m.start = total
	m.poses = {}
	for f = 0, m.length do
		m.poses[f] = poseAt(m, f)
	end
	total += m.length
end
keyframe(0, G)
for _, name in ORDER do
	local m = MOVES[name]
	for f = 0, m.length - 1 do
		keyframe((m.start + f + 1) / FPS, m.poses[f])
	end
end
seq.Parent = folder
local anim = Instance.new("Animation")
anim.AnimationId = KSP:RegisterKeyframeSequence(seq)
local track = animator:LoadAnimation(anim)

-- ---------------------------------------------------------------- the drawings
local limbs, stacks, streaks, target = {}, {}, {}, {}
local torsoPart, headPart = rig:WaitForChild("Torso"), rig:WaitForChild("Head")
for n in LIMB do
	local limb = rig:WaitForChild(n)
	limbs[n] = limb
	stacks[n] = {}
	for i = 1, 3 do
		stacks[n][i] = SmearFX.stack({ limb = limb, character = rig, ink = INK })
	end
	target[n] = limb.CFrame
end
-- A streak is ~27 ViewportFrames. Measured: with four of them alive (120 ViewportFrames in all, even with their
-- GUIs switched off) the sweeps' ghost pictures came out see-through. So a streak is BUILT a few frames before its
-- hit and destroyed after it; only the 12 stack viewports live all the time. Each one also gets a new tear.
local streakCount = 0
local function buildStreak(n)
	streakCount += 1
	return SmearFX.prepare({
		limb = limbs[n], character = rig, manual = true, seed = streakCount * 13 + #n, ink = INK,
		cover = { torsoPart, headPart },
		cframe = function()
			return target[n]
		end,
	})
end
local arcs = SmearFX.arcs({ count = 3, ink = INK })
local SLEEVE = {}
for n, limb in limbs do
	local sleeve = limb:FindFirstChild("Sleeve")
	SLEEVE[n] = sleeve and sleeve.Color or nil
end
local TOOTH = 1.6

local function centre(W, n, y)
	return W[n] * Vector3.new(0, y * limbs[n].Size.Y / 2, 0)
end
local function coverOf(W, names, skip)
	local list = {}
	for _, n in names do
		if n ~= skip then
			table.insert(list, { cf = W[n], size = SIZE[n] or limbs[n].Size })
		end
	end
	return list
end
local function clearStacks()
	for _, set in stacks do
		for _, st in set do
			st.clear()
		end
	end
	arcs.clear()
end

-- teeth behind every limb half that moved fast between two poses (the frame after a hit)
local function teeth(seed, p0, p1)
	local W0, W1 = world(p0), world(p1)
	local cover = coverOf(W1, ALL)
	local shown = 0
	for n in LIMB do
		for h, range in { { 0, 1 }, { -1, 0 } } do
			local mid = (range[1] + range[2]) / 2
			local vel = centre(W1, n, mid) - centre(W0, n, mid)
			local speed = vel.Magnitude
			if speed >= 0.3 then
				local size = math.min(1, speed / 0.8)
				shown += stacks[n][h].show({
					cf = W1[n], dir = vel, mode = "teeth", y0 = range[1], y1 = range[2],
					trail = { 0.14 * size, 0.66 * size }, th = { 0.045 * TOOTH, 0.12 * TOOTH }, drop = 0.22, seed = seed * 31 + h,
					upperColor = SLEEVE[n], cover = cover,
				})
			else
				stacks[n][h].clear()
			end
		end
		stacks[n][3].clear()
	end
	arcs.clear()
	return shown
end

-- a sweeping hit: the limb caught at three moments between two poses, plus arcs along its path
local function sweep(seed, limbName, pMid, p0, p1)
	local S = {}
	for i = 1, 9 do
		S[i] = world(blend(p0, p1, 0.12 + 0.88 * (i - 1) / 8))
	end
	local rng = Random.new(seed)
	local body = coverOf(world(pMid), ALL, limbName) -- everything still on screen: the swept limb is hidden
	local ghosts, shown = {}, 0
	for g, i in { 2, 5, 8 } do
		table.insert(ghosts, { stack = stacks[limbName][g], q = {
			cf = S[i][limbName], dir = centre(S[i + 1], limbName, -0.5) - centre(S[i - 1], limbName, -0.5), mode = "ghost",
			y0 = -1, y1 = (g == 3) and 1 or 0.3, trail = { -0.1, 0.42 }, lead = { -0.14, 0.2 },
			th = { 0.05 * TOOTH, 0.15 * TOOTH }, drop = 0.08, seed = seed * 17 + i, upperColor = SLEEVE[limbName],
		} })
	end
	local function box(g)
		local size = limbs[limbName].Size
		local y0, y1 = g.q.y0, g.q.y1
		return { cf = g.q.cf * CFrame.new(0, (y0 + y1) / 2 * size.Y / 2, 0), size = Vector3.new(size.X, (y1 - y0) / 2 * size.Y, size.Z) }
	end
	local all = table.clone(body)
	for _, g in ghosts do
		table.insert(all, box(g))
	end
	for _, g in ghosts do
		local mine = table.clone(body)
		for _, other in ghosts do
			if other ~= g then
				table.insert(mine, box(other))
			end
		end
		g.q.cover = mine
		shown += g.stack.show(g.q)
	end
	local function path(y)
		local pts = {}
		for i = 1, 9 do
			pts[i] = centre(S[i], limbName, y)
		end
		return pts
	end
	arcs.show({
		{ points = path(-1), width = 0.15, color = limbs[limbName].Color, s0 = 0, s1 = 1, ext = 0.22, side = rng:NextInteger(0, 1) * 2 - 1 },
		{ points = path(-0.2), width = 0.08, color = SLEEVE[limbName] or limbs[limbName].Color, s0 = 0.1, s1 = 0.85, ext = 0.15, side = rng:NextInteger(0, 1) * 2 - 1 },
	}, all)
	return shown
end

-- ---------------------------------------------------------------- light, camera, a small label
local Lighting = game:GetService("Lighting")
Lighting.Ambient, Lighting.OutdoorAmbient = Color3.fromRGB(205, 206, 214), Color3.fromRGB(205, 206, 214)
Lighting.EnvironmentDiffuseScale, Lighting.EnvironmentSpecularScale, Lighting.Brightness = 0, 0, 1

local cam = workspace.CurrentCamera
cam.CameraType = Enum.CameraType.Scriptable
RunService:BindToRenderStep("_SmearCam", Enum.RenderPriority.Camera.Value + 1, function()
	cam.FieldOfView = 30
	cam.CFrame = CFrame.lookAt(ORIGIN + Vector3.new(12.5, 3.8, -4.2), ORIGIN + Vector3.new(0, 2.7, -1.2))
end)

local screen = Instance.new("ScreenGui")
screen.Name = "_SmearLabel"
screen.ResetOnSpawn = false
screen.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
local label = Instance.new("TextLabel")
label.BackgroundTransparency, label.Size, label.Position = 1, UDim2.fromOffset(700, 60), UDim2.new(0, 40, 1, -100)
label.Font, label.TextSize, label.TextColor3 = Enum.Font.GothamBlack, 40, Color3.new(1, 1, 1)
label.TextStrokeTransparency, label.TextXAlignment, label.Text = 0, Enum.TextXAlignment.Left, ""
label.Parent = screen

-- ---------------------------------------------------------------- the player: input -> moves -> frames
local DRAW_DELAY = 1
local SLOW = workspace:GetAttribute("SmearSlow") or 1
local current = { move = MOVES.idle, f = 0 } -- what is on screen
local buffered = nil -- "M1" | "M2": one press is remembered until the current move can be cancelled
local m1Count, pressed, idleFrames = 0, {}, 0
local hitCount = 0

local function press(button)
	buffered = button
end
UserInputService.InputBegan:Connect(function(input, processed)
	if processed then
		return
	end
	if input.UserInputType == Enum.UserInputType.MouseButton1 then
		press("M1")
	elseif input.UserInputType == Enum.UserInputType.MouseButton2 then
		press("M2")
	end
end)

local function nextMove() -- the move a buffered press starts now, or nil
	if buffered == "M1" and m1Count < #M1_STRING then
		m1Count += 1
		table.insert(pressed, "M1")
		return MOVES[M1_STRING[m1Count]]
	elseif buffered == "M2" then
		local heavy = (m1Count >= 2) and MOVES.roundhouse or MOVES.uppercut
		m1Count = #M1_STRING -- a heavy ends the string
		table.insert(pressed, "M2")
		return heavy
	end
	return nil
end

local function advance() -- one animation frame forward
	local m, f = current.move, current.f + 1
	local canCancel = m.loop or (m.cancel and f >= m.cancel)
	if buffered and canCancel then
		if m.loop then
			m1Count, pressed = 0, {}
		end
		local nm = nextMove()
		buffered = nil
		if nm then
			current.move, current.f = nm, 1 -- straight into its wind-up
			label.Text = table.concat(pressed, "  ")
			return
		end
	end
	if f >= m.length then
		if m.loop then
			f = 0
		else
			current.move, current.f = MOVES.idle, 0
			m1Count, idleFrames = 0, 0
			return
		end
	end
	current.f = f
	if m.loop then
		idleFrames += 1
		if idleFrames == 20 then
			pressed = {}
			label.Text = ""
		end
	end
end

-- the drawings for the frame now on screen (called one render frame after its pose was set)
local shownStreak = nil
local hiddenParts = {}
local bodyOutline = rig:FindFirstChildOfClass("Highlight")
if bodyOutline and INK == 0 then -- no outline anywhere: the dummy loses its own line too
	bodyOutline:Destroy()
	bodyOutline = nil
end
local function draw(m, f)
	if shownStreak then
		shownStreak.hide()
		shownStreak.destroy()
		shownStreak = nil
	end
	for p, t in hiddenParts do
		p.Transparency = t
	end
	table.clear(hiddenParts)
	if bodyOutline then -- a Highlight's line draws THROUGH world GUIs: off for the one frame a sweep is drawn over the body
		bodyOutline.Enabled = not (m.hit and f == m.hit and m.kind == "sweep")
	end
	if m.hit and f == m.hit then
		hitCount += 1
		if m.kind == "streak" then
			clearStacks()
			shownStreak = streaks[m.limb] or buildStreak(m.limb)
			streaks[m.limb] = nil
			shownStreak.show()
		else
			sweep(hitCount, m.limb, m.poses[f], m.poses[f - 1], m.poses[f + 1])
			local limb = limbs[m.limb]
			for _, p in { limb, table.unpack(limb:GetDescendants()) } do
				if p:IsA("BasePart") then
					hiddenParts[p] = p.Transparency
					p.Transparency = 1
				end
			end
		end
	elseif m.hit and f == m.hit + 1 then
		teeth(hitCount, m.poses[f - 1], m.poses[f])
	else
		clearStacks()
	end
	-- get the streak for a coming hit ready: it draws the limb nearly landed (0.83 of the way through the hit)
	if m.hit and m.kind == "streak" and f >= m.hit - 3 and f < m.hit then
		target[m.limb] = world(blend(m.poses[m.hit - 1], m.poses[m.hit + 1], 0.83))[m.limb]
		if not streaks[m.limb] then
			streaks[m.limb] = buildStreak(m.limb)
		end
		streaks[m.limb].arm()
	end
	workspace:SetAttribute("SmearLog", string.format("hits=%d move=%s f=%d", hitCount, m.name, f))
end

-- a set of combos on a loop, pressed like a player would (for recording)
local DEMO = {
	{ 20, "M1" }, { 6, "M1" }, { 6, "M1" }, { 7, "M1" }, -- jab, cross, hook, front kick
	{ 50, "M1" }, { 6, "M1" }, { 6, "M2" }, -- jab, cross, roundhouse
	{ 55, "M1" }, { 6, "M2" }, -- jab, uppercut
	{ 55, "M2" }, -- uppercut
	{ 50, "M1" }, { 6, "M1" }, { 6, "M1" }, { 7, "M2" }, -- jab, cross, hook, roundhouse
	{ 35, nil },
}
local demoOn, demoStep, demoWait = workspace:GetAttribute("SmearDemo") == true, 1, DEMO[1][1]

track:Play(0)
track:AdjustSpeed(0)
track.TimePosition = (MOVES.idle.start + 0.5) / FPS
local clock, frameIndex, renderFrame, queue = 0, 0, 0, {}
RunService:BindToRenderStep("_SmearCombo", Enum.RenderPriority.Last.Value, function(dt)
	renderFrame += 1
	local due = queue[renderFrame]
	if due then
		queue[renderFrame] = nil
		local ok, err = pcall(draw, due[1], due[2])
		if not ok then
			workspace:SetAttribute("SmearLog", "ERROR " .. tostring(err))
		end
	end
	if workspace:GetAttribute("SmearHoldAt") == current.move.name .. ":" .. current.f then
		return -- frozen on this frame (for a still), e.g. SmearHoldAt = "roundhouse:6"
	end
	clock += dt / SLOW
	local n = math.floor(clock * FPS + 0.25)
	if n == frameIndex then
		return
	end
	frameIndex = n
	if demoOn then
		demoWait -= 1
		if demoWait <= 0 then
			if DEMO[demoStep][2] then
				press(DEMO[demoStep][2])
			end
			demoStep = demoStep % #DEMO + 1
			demoWait = DEMO[demoStep][1]
		end
	end
	advance()
	local m, f = current.move, current.f
	track.TimePosition = (m.start + f + 0.5) / FPS
	queue[renderFrame + DRAW_DELAY] = { m, f }
end)
workspace:SetAttribute("SmearLog", "ready rig=" .. which)
