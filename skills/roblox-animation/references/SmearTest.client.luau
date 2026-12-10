-- Studio test for SmearFX v2. A rig loops a jab; the marker "Smear" on its in-between frame swaps the arm for a
-- one-frame streak built from the arm itself.
--   workspace attribute SmearRig  = "block" (grey dummy, as in the Blender study) | "avatar" (the player's own
--                                   avatar as R6, built by SmearRigs.server.luau)
--   workspace attribute SmearHold = seconds to freeze on the smear (for a capture); 0 = real time
local RunService = game:GetService("RunService")
local KSP = game:GetService("KeyframeSequenceProvider")
local SmearFX = require(game.ReplicatedStorage:WaitForChild("_SmearTest"):WaitForChild("SmearFX"))

local which = workspace:GetAttribute("SmearRig") or "block"
local ORIGIN = Vector3.new(which == "avatar" and 40 or 0, 400, 0)
local WHITE, GREY = Color3.fromRGB(245, 246, 250), Color3.fromRGB(153, 158, 171)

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

local floor = part("Floor", Vector3.new(60, 1, 60), Color3.fromRGB(120, 133, 158), folder)
floor.Anchored = true
floor.CFrame = CFrame.new(ORIGIN - Vector3.new(0, 0.5, 0))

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
		if isArm then -- two-tone arm as in the study: a grey sleeve on the upper half (rides inside the arm part)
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
	local hl = Instance.new("Highlight") -- ink line round the body, to sit beside the smear's ink
	hl.FillTransparency, hl.OutlineColor, hl.OutlineTransparency = 1, Color3.fromRGB(22, 23, 33), 0
	hl.DepthMode = Enum.HighlightDepthMode.Occluded
	hl.Parent = rig
end
local hum = rig:WaitForChild("Humanoid")
local animator = hum:FindFirstChildOfClass("Animator") or Instance.new("Animator", hum)
local hrp = rig:WaitForChild("HumanoidRootPart")
ORIGIN = hrp.Position - Vector3.new(0, 3, 0)
floor.CFrame = CFrame.new(ORIGIN - Vector3.new(0, 0.5, 0))

-- joints by the part they move; a pose is written in the PARENT part's axes and converted for each Motor6D
-- (standard R6 joints carry a rotation in C0/C1; the block dummy's do not)
local motor = {}
for _, m in rig:GetDescendants() do
	if m:IsA("Motor6D") and m.Part1 then
		motor[m.Part1.Name] = m
	end
end
local function toJoint(name, R)
	local r = motor[name].C0.Rotation
	return r:Inverse() * R * r
end

local rad = math.rad
local function limbCF(fwd, inward, side)
	return CFrame.Angles(0, rad(inward) * side, 0) * CFrame.Angles(rad(fwd), 0, 0)
end
local function pose(lean, yaw, rs, ls, rh, lh)
	return {
		Torso = CFrame.Angles(0, rad(yaw), 0) * CFrame.Angles(rad(-lean), 0, 0),
		Head = CFrame.Angles(rad(lean * 0.6), rad(-yaw * 0.8), 0),
		["Right Arm"] = limbCF(rs[1], rs[2], 1),
		["Left Arm"] = limbCF(ls[1], ls[2], -1),
		["Right Leg"] = limbCF(rh, 0, 1),
		["Left Leg"] = limbCF(lh, 0, -1),
	}
end
local G = pose(9, -6, { 128, 34 }, { 132, 30 }, -16, 20)
local W = pose(7, -15, { 136, 38 }, { 132, 30 }, -16, 20)
local J = pose(17, 30, { 97, -30 }, { 126, 40 }, -30, 30)
local F = 1 / 30
local keys = { { 0, G }, { 15 * F, W }, { 17 * F, J }, { 21 * F, J }, { 25 * F, G }, { 36 * F, G } }

local seq = Instance.new("KeyframeSequence")
seq.Name = "SmearJab"
seq.Loop = true
seq.Priority = Enum.AnimationPriority.Action
for _, k in keys do
	local kf = Instance.new("Keyframe")
	kf.Time = k[1]
	local root = Instance.new("Pose")
	root.Name = "HumanoidRootPart"
	root.Parent = kf
	local t = Instance.new("Pose")
	t.Name, t.CFrame, t.EasingStyle = "Torso", toJoint("Torso", k[2].Torso), Enum.PoseEasingStyle.Linear
	t.Parent = root
	for name, cf in k[2] do
		if name ~= "Torso" then
			local p = Instance.new("Pose")
			p.Name, p.CFrame, p.EasingStyle = name, toJoint(name, cf), Enum.PoseEasingStyle.Linear
			p.Parent = t
		end
	end
	kf.Parent = seq
end
local mk = Instance.new("Keyframe") -- the in-between frame: no poses, just the marker
mk.Time = 16 * F
local marker = Instance.new("KeyframeMarker")
marker.Name = "Smear"
marker.Parent = mk
mk.Parent = seq
seq.Parent = folder

local anim = Instance.new("Animation")
anim.AnimationId = KSP:RegisterKeyframeSequence(seq)
local track = animator:LoadAnimation(anim)

-- where the arm is when it has nearly landed (0.83 of the way from wind-up to landed), by forward kinematics:
-- the study draws the streak there, so it leads into the next frame
local function nearlyLanded()
	local function world(name, parentCF, u)
		local m = motor[name]
		local T = toJoint(name, W[name]):Lerp(toJoint(name, J[name]), u)
		return parentCF * m.C0 * T * m.C1:Inverse()
	end
	return world("Right Arm", world("Torso", hrp.CFrame, 0.83), 0.83)
end

local cam = workspace.CurrentCamera
cam.CameraType = Enum.CameraType.Scriptable
RunService:BindToRenderStep("_SmearCam", Enum.RenderPriority.Camera.Value + 1, function()
	cam.FieldOfView = 30 -- the study's 38 mm lens at 16:9
	cam.CFrame = CFrame.lookAt(ORIGIN + Vector3.new(6.6, 4.35, 3.0), ORIGIN + Vector3.new(0, 3.75, -2.3))
end)

local arm = rig:WaitForChild("Right Arm")
local fired = 0
local smear
local function prepare()
	if smear then
		smear.destroy()
	end
	local hold = workspace:GetAttribute("SmearHold")
	smear = SmearFX.prepare({ limb = arm, character = rig, cover = { rig:WaitForChild("Torso"), rig:WaitForChild("Head") }, hold = (hold and hold > 0) and hold or nil, cframe = nearlyLanded, seed = fired + 1 })
end
prepare()
track:GetMarkerReachedSignal("Smear"):Connect(function()
	fired += 1
	local hold = workspace:GetAttribute("SmearHold")
	if hold and hold > 0 then
		track:AdjustSpeed(0)
	end
	local ok, r = pcall(smear.play)
	track:AdjustSpeed(1)
	if ok then
		workspace:SetAttribute("SmearLog", string.format("fired=%d frames=%d seconds=%.4f rows=%d clothed=%s armBack=%s", fired, r.frames, r.seconds, r.rows, tostring(r.clothed), tostring(arm.Transparency == 0)))
	else
		workspace:SetAttribute("SmearLog", "ERROR " .. tostring(r))
	end
	prepare() -- a fresh, differently torn streak for the next punch
end)
track:Play(0)
workspace:SetAttribute("SmearLog", "ready rig=" .. which)
