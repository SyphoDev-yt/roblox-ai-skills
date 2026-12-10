-- Studio test: the RUN from the Blender study (rig_anim.py, shot 1) with its three drawings, in a playtest.
-- An 18-frame run at 30 fps, stepped (held poses, as animated). Every half-cycle:
--   frame 0  the pose has just landed  -> teeth trail behind every fast limb
--   frame 7  the limbs start to go     -> small teeth on the lower halves
--   frame 8  the swap itself           -> limbs hidden; ghosts of the legs and arms + arcs along the foot / hand paths
--   workspace attribute SmearRig  = "block" | "avatar"      SmearHoldFrame = frame number (0-17) to freeze on, or nil
--   SmearSlow = 4 plays at quarter speed
local RunService = game:GetService("RunService")
local KSP = game:GetService("KeyframeSequenceProvider")
local SmearFX = require(game.ReplicatedStorage:WaitForChild("_SmearTest"):WaitForChild("SmearFX"))

local which = workspace:GetAttribute("SmearRig") or "block"
local ORIGIN = Vector3.new(which == "avatar" and 40 or 0, 400, 0)
local WHITE, GREY = Color3.fromRGB(245, 246, 250), Color3.fromRGB(153, 158, 171)
local FPS, HALF = 30, 9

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

-- ---------------------------------------------------------------- poses (rig_anim.py, converted)
-- Blender: Z up, faces -Y, "R" is -X. Roblox: (x, y, z) -> (-x, z, y). A Blender XYZ euler (a, b, c) becomes:
local rad = math.rad
local function E(a, b, c)
	return CFrame.Angles(0, rad(c), 0) * CFrame.Angles(0, 0, rad(b)) * CFrame.Angles(rad(-a), 0, 0)
end
local KEYS = { "rot", "neck", "rs", "ls", "rh", "lh", "air" }
local function P(t)
	return { rot = t.rot, neck = t.neck, rs = t.rs, ls = t.ls, rh = t.rh, lh = t.lh, air = { t.air or 0 } }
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
local function mirror(p)
	return {
		rot = { p.rot[1], -p.rot[2], -p.rot[3] },
		neck = { p.neck[1], -p.neck[2], -p.neck[3] },
		rs = p.ls, ls = p.rs, rh = p.lh, lh = p.rh, air = p.air,
	}
end
local A = P({ rot = { 40, 0, 16 }, neck = { -30, 0, -12 }, rs = { 118, 6, 6 }, ls = { -42, 10, 0 }, rh = { -18, 0, 0 }, lh = { 88, 0, 0 } })
local A2 = P({ rot = { 42, 0, 18 }, neck = { -30, 0, -12 }, rs = { 127, 6, 6 }, ls = { -51, 10, 0 }, rh = { -26, 0, 0 }, lh = { 95, 0, 0 } })
local B, B2 = mirror(A), mirror(A2)
local function parts(s) -- frame 0..17 -> held pose, its drifted end, the next pose, index in the half-cycle
	local k = s % HALF
	if s < HALF then
		return A, A2, B, k
	end
	return B, B2, A, k
end
local function runPose(s)
	local X, X2, Y, k = parts(s)
	if k <= 6 then
		return blend(X, X2, 1 - (1 - k / 6) ^ 2)
	elseif k == 7 then
		return blend(X2, Y, 0.12)
	end
	local p = blend(X2, Y, 0.5)
	p.air = { 0.16 }
	return p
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
local SIZE = { Torso = Vector3.new(2, 2, 1), Head = Vector3.new(1.2, 1.2, 1.2) }
-- world CFrames of every part for a pose, stood on the ground (lowest corner at "air" studs), as the study does
local function world(p)
	local out = { Torso = CFrame.new(ORIGIN + Vector3.new(0, 3, 0)) * rel("Torso", p) }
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

-- ---------------------------------------------------------------- the animation: 18 held frames + markers
local seq = Instance.new("KeyframeSequence")
seq.Name = "SmearRun"
seq.Loop = true
seq.Priority = Enum.AnimationPriority.Action
local function keyframe(time, s, mark)
	local W = world(runPose(s))
	local kf = Instance.new("Keyframe")
	kf.Time = time
	local root = Instance.new("Pose")
	root.Name = "HumanoidRootPart"
	root.Parent = kf
	local function pose(name, parentCF, parentPose)
		local m = motor[name]
		local p = Instance.new("Pose")
		p.Name = name
		p.CFrame = m.C0:Inverse() * parentCF:ToObjectSpace(W[name]) * m.C1 -- works for any joint layout
		p.EasingStyle = Enum.PoseEasingStyle.Constant
		p.Parent = parentPose
		return p
	end
	local t = pose("Torso", hrp.CFrame, root)
	for _, n in NAMES do
		pose(n, W.Torso, t)
	end
	if mark then
		local k = s % HALF
		if k == 0 or k == 7 or k == 8 then -- kept for reference; the test does not use the signal (see below)
			local mk = Instance.new("KeyframeMarker")
			mk.Name, mk.Value = "Smear", tostring(s)
			mk.Parent = kf
		end
	end
	kf.Parent = seq
end
-- Measured: with Constant easing the engine shows the NEXT keyframe's pose between two keyframes. So the pose for
-- frame s is stored on the keyframe at the END of that frame.
keyframe(0, 2 * HALF - 1, false)
for s = 0, 2 * HALF - 1 do
	keyframe((s + 1) / FPS, s, true)
end
seq.Parent = folder
local anim = Instance.new("Animation")
anim.AnimationId = KSP:RegisterKeyframeSequence(seq)
local track = animator:LoadAnimation(anim)

-- ---------------------------------------------------------------- the drawings
local limbs, stacks = {}, {}
for n in LIMB do
	limbs[n] = rig:WaitForChild(n)
	stacks[n] = { SmearFX.stack({ limb = limbs[n], character = rig }), SmearFX.stack({ limb = limbs[n], character = rig }) }
end
local arcs = SmearFX.arcs({ count = 6 })
local SLEEVE = {} -- colour of a part riding on the limb's upper half (the dummy's grey sleeve): bars beside it use it
for n, limb in limbs do
	local sleeve = limb:FindFirstChild("Sleeve")
	SLEEVE[n] = sleeve and sleeve.Color or nil
end
local TOOTH = 1.6 -- the cel look's tooth size

local function centre(W, n, y) -- a point on the limb: y = -1 foot / fist end, 0 middle, 1 hip / shoulder
	return W[n] * Vector3.new(0, y * limbs[n].Size.Y / 2, 0)
end
local function clearAll()
	for _, pair in stacks do
		pair[1].clear()
		pair[2].clear()
	end
	arcs.clear()
end

local function coverOf(W, names) -- the body the ink must not be drawn over
	local list = {}
	for _, n in names do
		table.insert(list, { cf = W[n], size = SIZE[n] or limbs[n].Size })
	end
	return list
end
local BODY, ALL = { "Torso", "Head" }, { "Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg" }

local function fringe(s, s0, s1, lowerOnly)
	local W0, W1 = world(s0), world(s1)
	local cover = coverOf(W1, ALL)
	local shown = 0
	for n in LIMB do
		for h, range in { { 0, 1 }, { -1, 0 } } do -- upper half, lower half: each with its own speed
			if not (lowerOnly and h == 1) then
				local mid = (range[1] + range[2]) / 2
				local vel = centre(W1, n, mid) - centre(W0, n, mid)
				local speed = vel.Magnitude
				if speed >= 0.3 then -- a slow part gets no teeth
					local size = math.min(1, speed / 0.8)
					shown += stacks[n][h].show({
						cf = W1[n], dir = vel, mode = "teeth", y0 = range[1], y1 = range[2],
						trail = { 0.14 * size, 0.66 * size }, th = { 0.045 * TOOTH, 0.12 * TOOTH }, drop = 0.22, seed = s * 31 + h,
						upperColor = SLEEVE[n], cover = cover,
					})
				else
					stacks[n][h].clear()
				end
			else
				stacks[n][h].clear()
			end
		end
	end
	return shown
end

local function swirl(s, X2, Y)
	local S = {}
	for i = 1, 9 do
		S[i] = world(blend(X2, Y, 0.12 + 0.88 * (i - 1) / 8))
	end
	local rng = Random.new(s)
	local cover = coverOf(world(runPose(s)), BODY) -- the limbs are hidden on this frame: only torso and head
	local flip = rng:NextInteger(0, 1)
	local list, shown, ghosts = {}, 0, {}
	local function path(n, y)
		local pts = {}
		for i = 1, 9 do
			pts[i] = centre(S[i], n, y)
		end
		return pts
	end
	for side, names in { { "Right Leg", "Right Arm" }, { "Left Leg", "Left Arm" } } do
		local leg, arm = names[1], names[2]
		-- leg ghosts: mostly the lower leg, caught at moments of its swing; three in all across the two legs
		local at = (side - 1 == flip) and { 2, 8 } or { 5 }
		for g = 1, 2 do
			local i = at[g]
			if i then
				table.insert(ghosts, { stack = stacks[leg][g], limb = leg, q = {
					cf = S[i][leg], dir = centre(S[i + 1], leg, -0.5) - centre(S[i - 1], leg, -0.5), mode = "ghost",
					y0 = -1, y1 = 0.12, trail = { -0.12, 0.34 }, lead = { -0.12, 0.24 }, th = { 0.05 * TOOTH, 0.15 * TOOTH }, drop = 0.07, seed = s * 17 + i,
				} })
			else
				stacks[leg][g].clear()
			end
		end
		-- arm ghost: one feather per arm
		local i = rng:NextInteger(0, 1) == 0 and 4 or 6
		table.insert(ghosts, { stack = stacks[arm][1], limb = arm, q = {
			cf = S[i][arm], dir = centre(S[i + 1], arm, -0.5) - centre(S[i - 1], arm, -0.5), mode = "ghost",
			y0 = -1, y1 = 1, trail = { 0, 0.5 }, lead = { -0.2, 0.1 }, th = { 0.06 * TOOTH, 0.15 * TOOTH }, drop = 0.15, seed = s * 13 + i,
			upperColor = SLEEVE[arm],
		} })
		stacks[arm][2].clear()
		-- arcs along the paths of the foot, the hand and (one leg) the knee
		local function arc(n, y, width, full)
			table.insert(list, {
				points = path(n, y), width = width * rng:NextNumber(0.8, 1.25), color = limbs[n].Color,
				s0 = full and 0 or rng:NextNumber(0, 0.3), s1 = full and 1 or rng:NextNumber(0.65, 1),
				ext = rng:NextNumber(0.1, 0.3), side = rng:NextInteger(0, 1) * 2 - 1,
			})
		end
		arc(leg, -1, 0.13, true)
		arc(arm, -1, 0.08, false)
		if side - 1 == flip then
			arc(leg, 0, 0.07, false)
		end
	end
	-- ink only against the background: each ghost's ink is cut over the body AND over every other ghost, and the
	-- arcs' ink over all of them, so the swirl is one shape with one outline (no lines inside it)
	local function box(g) -- the part of the limb a ghost shows, as a cover entry
		local size = limbs[g.limb].Size
		local y0, y1 = g.q.y0, g.q.y1
		return { cf = g.q.cf * CFrame.new(0, (y0 + y1) / 2 * size.Y / 2, 0), size = Vector3.new(size.X, (y1 - y0) / 2 * size.Y, size.Z) }
	end
	local all = table.clone(cover)
	for _, g in ghosts do
		table.insert(all, box(g))
	end
	for _, g in ghosts do
		local mine = table.clone(cover)
		for _, other in ghosts do
			if other ~= g then
				table.insert(mine, box(other))
			end
		end
		g.q.cover = mine
		shown += g.stack.show(g.q)
	end
	arcs.show(list, all)
	return shown
end

-- flat, bright light for the test (client side, playtest only): the study's cel look has no dark side
local Lighting = game:GetService("Lighting")
Lighting.Ambient, Lighting.OutdoorAmbient = Color3.fromRGB(205, 206, 214), Color3.fromRGB(205, 206, 214)
Lighting.EnvironmentDiffuseScale, Lighting.EnvironmentSpecularScale, Lighting.Brightness = 0, 0, 1

-- ---------------------------------------------------------------- camera (the study's shot 1: 40 mm lens)
local cam = workspace.CurrentCamera
cam.CameraType = Enum.CameraType.Scriptable
RunService:BindToRenderStep("_SmearCam", Enum.RenderPriority.Camera.Value + 1, function()
	cam.FieldOfView = 28.4
	cam.CFrame = CFrame.lookAt(ORIGIN + Vector3.new(-11.3, 3.7, -2.3), ORIGIN + Vector3.new(0, 2.3, -0.8))
end)

-- TIMING (measured here by logging every engine step and tiling every recorded frame at quarter speed):
--   * with Constant easing the engine shows the NEXT keyframe's pose (see the keyframes above);
--   * the marker signal fires a step after the pose has changed;
--   * a pose set through TimePosition reaches the screen one render frame AFTER a Transparency / GUI change made
--     on the same step.
-- So the SCRIPT owns the clock: the track is paused and scrubbed. On each new animation frame the pose is set
-- first, and the drawings and the limb hiding one render frame later (DRAW_DELAY), so they land together.
local DRAW_DELAY = workspace:GetAttribute("SmearDrawDelay") or 1
local SLOW = workspace:GetAttribute("SmearSlow") or 1 -- 4 = quarter speed (for recording: a window capture drops frames)
local fired, lastShown, current = 0, 0, -1
local hidden, queue = {}, {}
local function hideLimbs()
	for _, limb in limbs do
		for _, p in { limb, table.unpack(limb:GetDescendants()) } do
			if p:IsA("BasePart") then
				hidden[p] = p.Transparency
				p.Transparency = 1
			end
		end
	end
end
local function draw(s)
	for p, t in hidden do
		p.Transparency = t
	end
	table.clear(hidden)
	local X, X2, Y, k = parts(s)
	if k == 0 or k == 7 or k == 8 then
		fired += 1
		local ok, err = pcall(function()
			arcs.clear()
			if k == 0 then
				lastShown = fringe(s, blend(mirror(X2), X, 0.8), X, false)
			elseif k == 7 then
				lastShown = fringe(s, X2, blend(X2, Y, 0.12), true)
			else
				lastShown = swirl(s, X2, Y)
				hideLimbs()
			end
		end)
		workspace:SetAttribute("SmearLog", ok and string.format("fired=%d frame=%d bars=%d", fired, s, lastShown) or ("ERROR " .. tostring(err)))
	else
		clearAll()
	end
end
track:Play(0)
track:AdjustSpeed(0)
local clock, renderFrame = 0, 0
RunService:BindToRenderStep("_SmearRun", Enum.RenderPriority.Last.Value, function(dt)
	renderFrame += 1
	local due = queue[renderFrame]
	if due then
		queue[renderFrame] = nil
		draw(due)
	end
	local hold = workspace:GetAttribute("SmearHoldFrame")
	if hold ~= current or current < 0 then
		clock += dt / SLOW
	end
	-- + 0.25: at 60 fps a render frame is exactly half an animation frame, so without it the frame boundaries
	-- fall ON render frames and rounding made frames last 1 or 3 renders instead of 2
	local s = math.floor(clock * FPS + 0.25) % (2 * HALF)
	if s == current then
		return
	end
	current = s
	track.TimePosition = (s + 0.5) / FPS
	if DRAW_DELAY == 0 then
		draw(s)
	else
		queue[renderFrame + DRAW_DELAY] = s
	end
end)
workspace:SetAttribute("SmearLog", "ready rig=" .. which)
