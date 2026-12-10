-- ViewportArt.client.lua (roblox-ui, 2026-12-03): the game's OWN models as live UI art, no image upload.
--
-- Every ViewportFrame under PlayerGui with a "ViewModel" attribute gets a posed clone of that model, framed by its
-- bounding box. ui_build emits these from a spec frame with "frameClass": "ViewportFrame" and "attrs": {ViewModel = ...};
-- the PNG mockup draws the frame's previewOnly child (a studio_photo.py capture) instead, so preview and game match.
--
-- Attributes (all optional except ViewModel):
--   ViewModel        "ReplicatedStorage.Looks.Hero" - dotted path, waited for (10 s)
--   ViewParts        "Bomb,Fuse" - copy only these parts (an effect kit), laid out round ViewMain (default: first)
--   ViewForceVisible true - Transparency 0 on the copied parts (kits often start invisible and fade in at runtime)
--   ViewPose         "fling" | "cheer" | "float" | "stand" | JSON {"RightShoulder":[0,0,128], ...} (R15 joint frames)
--   ViewRoot         "-8,14,16" - degrees, turns the whole model (default: the preset's)
--   ViewFov          30 - camera field of view
--   ViewFill         0.85 - share of the frame's height the model fills
--   ViewSpin         0 - degrees per second about Y while the frame is visible (costs a re-render every frame: use on
--                    one hero card, not a grid of 30)
--
-- Why a ViewportFrame and not a photo: the model is the real, current one (no re-shoot after a re-skin), nothing is
-- uploaded, and it can turn. What it cannot show: particles, beams, trails, neon bloom and post effects (ViewportFrames
-- do not render them), so a flaming meteor or a glowing aura still needs a photo (studio_photo.py + photo_cutout.py
-- --halo). A ViewportFrame inside a SurfaceGui parented in the WORLD draws nothing: put that SurfaceGui in PlayerGui
-- with an Adornee (measured 2026-11-11). Classic Shirt/Pants draw on a model that keeps its Humanoid.
--
-- In EDIT mode (no LocalPlayer) it builds the frames found in StarterGui once, so execute_luau can preview a page.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")

local R = math.rad
local POSES = {
	fling = { RightShoulder = { 0, 0, 128 }, LeftShoulder = { 0, 0, -140 }, RightElbow = { 20, 0, 0 }, LeftElbow = { 30, 0, 0 },
		RightHip = { 0, 0, 24 }, LeftHip = { 0, 0, -30 }, RightKnee = { -20, 0, 0 }, LeftKnee = { -35, 0, 0 }, Neck = { -14, 0, -8 } },
	cheer = { RightShoulder = { 0, 0, 155 }, LeftShoulder = { 0, 0, -155 }, RightElbow = { 10, 0, 0 }, LeftElbow = { 10, 0, 0 },
		RightHip = { 0, 0, 10 }, LeftHip = { 0, 0, -10 }, Neck = { -10, 0, 0 } },
	float = { RightShoulder = { 0, 0, 100 }, LeftShoulder = { 0, 0, -100 }, RightElbow = { 25, 0, 0 }, LeftElbow = { 25, 0, 0 },
		RightHip = { 8, 0, 20 }, LeftHip = { -8, 0, -20 }, RightKnee = { -30, 0, 0 }, LeftKnee = { -20, 0, 0 }, Neck = { -8, 0, 0 } },
	stand = {},
}
local ROOTS = { fling = { -8, 14, 16 }, cheer = { 0, 12, 0 }, float = { -12, 16, -22 }, stand = { 0, 10, 0 } }

local function ang(t)
	t = t or { 0, 0, 0 }
	return CFrame.Angles(R(t[1]), R(t[2]), R(t[3]))
end

local function resolve(path: string): Instance?
	local node: Instance = game
	for seg in string.gmatch(path, "[^%.]+") do
		local nextNode = node:FindFirstChild(seg)
		if not nextNode and node == game then
			local ok, svc = pcall(game.GetService, game, seg)
			nextNode = ok and svc or nil
		end
		nextNode = nextNode or node:WaitForChild(seg, 10)
		if not nextNode then
			return nil
		end
		node = nextNode
	end
	return node
end

local function poseRig(m: Model, pose, rootRot)
	local joints = {}
	local hrp = m:FindFirstChild("HumanoidRootPart") or m.PrimaryPart
	for _, j in m:GetDescendants() do
		if j:IsA("Motor6D") and j.Part0 and j.Part1 then
			joints[j.Part1] = { name = j.Name, p0 = j.Part0, c0 = j.C0, c1 = j.C1 }
		elseif j:IsA("AnimationConstraint") and j.Attachment0 and j.Attachment1 then
			joints[j.Attachment1.Parent] = { name = j.Name, p0 = j.Attachment0.Parent, c0 = j.Attachment0.CFrame, c1 = j.Attachment1.CFrame }
		end
	end
	if not hrp then
		return
	end
	local placed = { [hrp] = hrp.CFrame * ang(rootRot) }
	local function place(part)
		if placed[part] then
			return placed[part]
		end
		local j = joints[part]
		if not j then
			return nil
		end
		local p0 = place(j.p0)
		if not p0 then
			return nil
		end
		local cf = p0 * j.c0 * ang(pose[j.name]) * j.c1:Inverse()
		placed[part] = cf
		return cf
	end
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			place(p)
		end
	end
	-- welded extras (accessories, held items) keep their offset to the body part they are welded to
	local extras = {}
	for _, w in m:GetDescendants() do
		local a, b
		if (w:IsA("JointInstance") and not w:IsA("Motor6D")) or w:IsA("WeldConstraint") then
			a, b = w.Part0, w.Part1
		elseif w:IsA("RigidConstraint") and w.Attachment0 and w.Attachment1 then
			a, b = w.Attachment0.Parent, w.Attachment1.Parent
		end
		if a and b then
			if placed[a] and not placed[b] then
				extras[b] = { partner = a, rel = a.CFrame:ToObjectSpace(b.CFrame) }
			elseif placed[b] and not placed[a] then
				extras[a] = { partner = b, rel = b.CFrame:ToObjectSpace(a.CFrame) }
			end
		end
	end
	for _, j in m:GetDescendants() do
		if j:IsA("Motor6D") or j:IsA("AnimationConstraint") or j:IsA("Weld") or j:IsA("WeldConstraint") or j:IsA("RigidConstraint") then
			j:Destroy()
		end
	end
	for p, cf in placed do
		p.Anchored = true
		p.CFrame = cf
	end
	for p, e in extras do
		p.Anchored = true
		p.CFrame = placed[e.partner] * e.rel
	end
	hrp.Transparency = 1
end

local function decode(v)
	if type(v) ~= "string" or v == "" then
		return nil
	end
	if POSES[v] then
		return POSES[v], ROOTS[v]
	end
	local ok, t = pcall(HttpService.JSONDecode, HttpService, v)
	return ok and t or nil
end

local function vec(s)
	if type(s) ~= "string" then
		return nil
	end
	local x, y, z = string.match(s, "([%-%d%.]+)%s*,%s*([%-%d%.]+)%s*,%s*([%-%d%.]+)")
	return x and { tonumber(x), tonumber(y), tonumber(z) } or nil
end

local function build(vf: ViewportFrame)
	if vf:GetAttribute("ViewBuilt") then
		return
	end
	vf:SetAttribute("ViewBuilt", true)
	task.spawn(function()
		local path = vf:GetAttribute("ViewModel")
		local src = resolve(path)
		if not src then
			warn("[ViewportArt] model not found:", path, "for", vf:GetFullName())
			return
		end
		local m: Model
		local partList = vf:GetAttribute("ViewParts")
		if type(partList) == "string" and partList ~= "" then
			m = Instance.new("Model")
			local list = {}
			for name in string.gmatch(partList, "[^,%s]+") do
				local p = src:FindFirstChild(name, true)
				if p and p:IsA("BasePart") then
					table.insert(list, p)
				end
			end
			local main = (vf:GetAttribute("ViewMain") and src:FindFirstChild(vf:GetAttribute("ViewMain"), true)) or list[1]
			for _, p in list do
				local c = p:Clone()
				c.Anchored = true
				if vf:GetAttribute("ViewForceVisible") then
					c.Transparency = 0
				end
				c.CFrame = main.CFrame:Inverse() * p.CFrame
				c.Parent = m
			end
		else
			m = (src :: any):Clone()
		end
		local pose, presetRoot = decode(vf:GetAttribute("ViewPose"))
		local rootRot = vec(vf:GetAttribute("ViewRoot")) or presetRoot
		if pose then
			poseRig(m, pose, rootRot)
		elseif rootRot then
			m:PivotTo(ang(rootRot))
		end
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				p.Anchored = true
				p.CastShadow = false
			end
		end
		-- recentre on the bounding box so the camera and the spin work about the model's middle
		local cf, size = m:GetBoundingBox()
		local shift = CFrame.new(-cf.Position)
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				p.CFrame = shift * p.CFrame
			end
		end
		m.WorldPivot = CFrame.new()
		local world = Instance.new("WorldModel")
		m.Parent = world
		world.Parent = vf
		local cam = Instance.new("Camera")
		cam.FieldOfView = vf:GetAttribute("ViewFov") or 30
		cam.Parent = vf
		vf.CurrentCamera = cam
		vf.Ambient = Color3.fromRGB(190, 190, 200)
		vf.LightColor = Color3.fromRGB(255, 250, 240)
		vf.LightDirection = Vector3.new(-0.6, -1, 0.5)
		local function frame()
			local w, h = vf.AbsoluteSize.X, vf.AbsoluteSize.Y
			local aspect = (h > 0) and w / h or 1
			local fill = vf:GetAttribute("ViewFill") or 0.85
			local need = math.max(size.Y, size.X / aspect)
			local d = need / fill / (2 * math.tan(R(cam.FieldOfView / 2))) + size.Z / 2
			cam.CFrame = CFrame.lookAt(Vector3.new(0, 0, -d), Vector3.zero) -- the model's front is -Z
		end
		frame()
		vf:GetPropertyChangedSignal("AbsoluteSize"):Connect(frame)
		local spin = vf:GetAttribute("ViewSpin") or 0
		if spin ~= 0 and RunService:IsRunning() then
			local a = 0
			RunService.RenderStepped:Connect(function(dt)
				if vf.Visible and vf.AbsoluteSize.X > 0 then
					a += R(spin) * dt
					m:PivotTo(CFrame.Angles(0, a, 0))
				end
			end)
		end
	end)
end

local player = Players.LocalPlayer
local rootGui = player and player:WaitForChild("PlayerGui") or game:GetService("StarterGui")
for _, d in rootGui:GetDescendants() do
	if d:IsA("ViewportFrame") and d:GetAttribute("ViewModel") then
		build(d)
	end
end
if player then
	rootGui.DescendantAdded:Connect(function(d)
		if d:IsA("ViewportFrame") then
			task.defer(function()
				if d:GetAttribute("ViewModel") then
					build(d)
				end
			end)
		end
	end)
end
return build
