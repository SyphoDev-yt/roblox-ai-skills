--!nocheck
--[[
CutscenePlayer: plays a data-driven cutscene. The timeline IS screen time, so any moment can be
evaluated on its own (edit-mode previews scrub straight to a frame) and play() simply walks it.

Everything that can be a pure function of t is one: actor poses, faces, camera, shake, colour
grade, depth of field, letterbox, flashes, impact frames, speed lines, name cards. Only things
that need simulation are fired once as events: VFX, sounds, debris, props breaking, and whole
roblox-vfx Studio kits (event "kit": a move's meshes/emitters/debris and, with a caster, the
move's own body animation, which owns that actor for the kit's DURATION + 0.7 s).

    local CutscenePlayer = require(ReplicatedStorage.Cutscene.CutscenePlayer)
    local p = CutscenePlayer.new(require(ReplicatedStorage.Cutscene.CutsceneData))
    p:play()                      -- client
    p:setup({ preview = true })   -- edit mode: p:evaluate(t), read p.cameraCFrame, p:cleanup()

Beyond poses and camera the data can carry: props (any part, keyed position/size/alpha, optionally
aimed at a target), beams (glowing cylinders that grow from one target toward another: energy
waves and beam struggles), looks (hair recolour per actor: a transformation), trails, env presets
(Lighting/Atmosphere/Sky swaps: a planet's sky turning into space), subtitles, afterimages.

R6 poses: each joint takes {x, y, z} degrees in the PARENT part's axes (torso for limbs and neck,
root part for the torso): x swings forward (limbs) / looks up (neck) / leans back (root), y turns
left, z raises the limb out to its own side (mirrored for left limbs, so one pose table reads the
same on both sides).
]]

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ContentProvider = game:GetService("ContentProvider")
local SoundService = game:GetService("SoundService")
local StarterGui = game:GetService("StarterGui")
local PhysicsService = game:GetService("PhysicsService")
local TweenService = game:GetService("TweenService")

-- A kit's parts never collide with the cast (measured: kit debris sapped a thrown body's
-- launch speed and a caster's limbs bumped the target). Both groups are registered in edit mode by
-- install_kits.lua; a client cannot register groups, so without them this does nothing.
local FX_GROUP, CAST_GROUP = "CutsceneFX", "CutsceneCast"
local function groupsReady()
	local ok, yes = pcall(function()
		return PhysicsService:IsCollisionGroupRegistered(FX_GROUP) and PhysicsService:IsCollisionGroupRegistered(CAST_GROUP)
	end)
	return ok and yes
end

-- Quick warm for a roblox-vfx kit (copied from roblox-vfx references/warm_kit.luau): draw every mesh and every emitter texture of the template once, for a few
-- frames, far above the stage, with the camera pointed at them (run under an opaque cover).
local function warmKit(template, base, cam, frames)
	local holder = Instance.new("Model")
	holder.Name = "KitWarm"
	local cols, i = 16, 0
	local function slot()
		local x, y = i % cols, i // cols
		i += 1
		return base * CFrame.new((x - cols / 2) * 5, -y * 5, 0)
	end
	local seenTex = {}
	for _, d in ipairs(template:GetDescendants()) do
		if d:IsA("MeshPart") then
			local c = d:Clone()
			for _, k in ipairs(c:GetChildren()) do if not k:IsA("SurfaceAppearance") then k:Destroy() end end
			c.Anchored = true; c.CanCollide = false; c.CanQuery = false; c.CanTouch = false
			c.Transparency = 0
			c.Size = c.Size * math.min(1, 4 / math.max(c.Size.Magnitude, 0.01))
			c.CFrame = slot()
			c.Parent = holder
		elseif d:IsA("ParticleEmitter") then
			local tex = d.Texture
			if tex ~= "" and not seenTex[tex] then
				seenTex[tex] = true
				local p = Instance.new("Part")
				p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false
				p.Transparency = 1; p.Size = Vector3.one
				p.CFrame = slot()
				local e = d:Clone()
				for _, k in ipairs(e:GetChildren()) do k:Destroy() end
				e.Enabled = false; e.Rate = 0; e.Speed = NumberRange.new(0); e.Acceleration = Vector3.zero
				e.Lifetime = NumberRange.new(1); e.Size = NumberSequence.new(3); e.Transparency = NumberSequence.new(0)
				e.LockedToPart = true
				e.Parent = p
				p.Parent = holder
			end
		end
	end
	holder.Parent = workspace
	for _, e in ipairs(holder:GetDescendants()) do if e:IsA("ParticleEmitter") then e:Emit(1) end end
	cam.CameraType = Enum.CameraType.Scriptable
	local rows = math.max(1, math.ceil(i / cols))
	local mid = base * CFrame.new(0, -(rows - 1) * 2.5, 0)
	cam.FieldOfView = 70
	cam.CFrame = CFrame.lookAt((mid * CFrame.new(0, 0, math.max(cols, rows) * 5)).Position, mid.Position)
	for _ = 1, (frames or 8) do RunService.RenderStepped:Wait() end
	holder:Destroy()
end

local P = {}
P.__index = P

local rad, clamp, floor, noise = math.rad, math.clamp, math.floor, math.noise

local JOINTS = {
	Root = { "HumanoidRootPart", "RootJoint", false },
	Neck = { "Torso", "Neck", false },
	RS = { "Torso", "Right Shoulder", false },
	LS = { "Torso", "Left Shoulder", true },
	RH = { "Torso", "Right Hip", false },
	LH = { "Torso", "Left Hip", true },
}
local PART_ALIAS = { Root = "HumanoidRootPart", Head = "hhead", RHand = "Right Arm", LHand = "Left Arm" }

local EASE = {
	linear = function(a) return a end,
	["in"] = function(a) return a * a end,
	out = function(a) return 1 - (1 - a) * (1 - a) end,
	inout = function(a) return a * a * (3 - 2 * a) end,
	pop = function(a) return a >= 1 and 1 or 1 - 2 ^ (-10 * a) end,
	back = function(a) local s = 1.7; a -= 1; return 1 + a * a * ((s + 1) * a + s) end,
	const = function() return 0 end,
}

local function v3(t) return Vector3.new(t[1], t[2], t[3]) end
local function lerp(a, b, k) return a + (b - a) * k end
local function lerpAngle(a, b, k)
	local d = (b - a + 180) % 360 - 180
	return a + d * k
end
local function c3(t) return Color3.fromRGB(t[1], t[2], t[3]) end

-- segment of a sorted key list containing t: returns k0, k1, eased alpha
local function segment(keys, t)
	local n = #keys
	if n == 0 then return nil end
	if t <= keys[1].t then return keys[1], keys[1], 0 end
	if t >= keys[n].t then return keys[n], keys[n], 0 end
	local lo, hi = 1, n
	while hi - lo > 1 do
		local mid = (lo + hi) // 2
		if keys[mid].t <= t then lo = mid else hi = mid end
	end
	local a, b = keys[lo], keys[hi]
	local f = (t - a.t) / math.max(b.t - a.t, 1e-6)
	return a, b, (EASE[b.ease or "inout"] or EASE.inout)(clamp(f, 0, 1))
end

local function lastAtOrBefore(list, t)
	local best = nil
	for _, e in ipairs(list) do
		if e.t <= t then best = e else break end
	end
	return best
end

function P.new(data)
	local self = setmetatable({}, P)
	self.data = data
	-- actor keys omit yaw / ease when they repeat the previous key's (data size): carry them forward
	for _, track in pairs(data.actors or {}) do
		local yaw, ease = 0, "inout"
		for _, k in ipairs(track.keys or {}) do
			if k.yaw == nil then k.yaw = yaw else yaw = k.yaw end
			if k.ease == nil then k.ease = ease else ease = k.ease end
		end
	end
	self.origin = v3(data.origin)
	-- runtime frame: a per-player scene plays wherever the
	-- player was caught, facing whoever caught them. setup({origin = Vector3, yaw = deg}) moves and
	-- turns the whole authored scene; every relative position goes through self.rot.
	self.rot, self.yawOff = CFrame.identity, 0
	self.duration = data.duration
	return self
end

---------------------------------------------------------------------------- setup

function P:setup(opts)
	opts = opts or {}
	if typeof(opts.origin) == "Vector3" then self.origin = opts.origin end
	if type(opts.yaw) == "number" then
		self.yawOff = opts.yaw
		self.rot = CFrame.Angles(0, math.rad(opts.yaw), 0)
	end
	self.maxPreload = opts.maxPreload
	self.preview = opts.preview == true
	self.live = Instance.new("Folder")
	self.live.Name = self.preview and "CutscenePreview" or "CutsceneLive"
	self.live.Parent = workspace
	local src = opts.actors or ReplicatedStorage:WaitForChild("CutsceneActors")
	self.actors = {}
	-- opts.rigs = {[actorName] = Model}: a rig of its OWN for that actor (e.g.
	-- each actor is one of the round's real players, built at runtime from their avatar, so
	-- "Player#2" can no longer be a second copy of one "Player" rig). opts.skip = {[actorName] =
	-- true}: leave that actor out entirely (fewer players than bearer slots).
	local rigs, skip = opts.rigs or {}, opts.skip or {}
	for name, _ in pairs(self.data.actors) do
		if skip[name] then
			continue
		end
		-- "Name#2" is a second copy of the Name rig (shadow clones, crowds)
		local own = rigs[name]
		local m = (if typeof(own) == "Instance" then own else src:WaitForChild(name:match("^(.-)#") or name)):Clone()
		m.Name = name
		if self.preview then
			-- edit mode draws every Attachment as a green gizmo; previews are for judging frames
			for _, d in ipairs(m:GetDescendants()) do
				if d:IsA("Attachment") then d:Destroy() end
			end
		end
		m.Parent = self.live
		local a = { model = m, motors = {}, rest = {}, face = m:FindFirstChild("face", true) }
		for key, spec in pairs(JOINTS) do
			local mo = m[spec[1]]:FindFirstChild(spec[2])
			a.motors[key] = mo
			a.rest[key] = mo.C0
		end
		self.actors[name] = a
	end
	self.props, self.propByName = {}, {}
	local function newPart(name, shape, material, color)
		local part = Instance.new("Part")
		part.Name = name; part.Anchored = true; part.CanCollide = false; part.CanQuery = false; part.CanTouch = false
		part.Shape = Enum.PartType[shape or "Block"]
		part.Material = Enum.Material[material or "SmoothPlastic"]
		part.Color = c3(color or { 255, 255, 255 }); part.CastShadow = false; part.Transparency = 1
		part.Size = Vector3.new(1, 1, 1); part.Parent = self.live
		return part
	end
	for _, pr in ipairs(self.data.props or {}) do
		local part = newPart(pr.name, pr.shape, pr.material, pr.color)
		part.Size = v3(pr.size)
		if pr.collide then part.CanCollide = true end   -- solid: ragdolls and debris land on it
		local rec = { part = part, keys = pr.keys, def = pr }
		table.insert(self.props, rec)
		self.propByName[pr.name] = rec
	end
	-- beams: outer glow, white core, and a ball at the head of the wave
	self.beams = {}
	for _, b in ipairs(self.data.beams or {}) do
		table.insert(self.beams, {
			def = b,
			outer = newPart(b.name .. "_glow", "Cylinder", "Neon", b.color),
			core = newPart(b.name .. "_core", "Cylinder", "Neon", b.core or { 255, 255, 255 }),
			head = newPart(b.name .. "_head", "Ball", "Neon", b.color),
		})
	end
	-- trails and looks per actor
	for name, a in pairs(self.actors) do
		local torso = a.model:FindFirstChild("Torso")
		if torso and (self.data.trails or {})[name] then
			local a0 = Instance.new("Attachment"); a0.Position = Vector3.new(0, 0.9, 0); a0.Parent = torso
			local a1 = Instance.new("Attachment"); a1.Position = Vector3.new(0, -0.9, 0); a1.Parent = torso
			local tr = Instance.new("Trail")
			tr.Attachment0, tr.Attachment1 = a0, a1
			tr.Lifetime = 0.35; tr.LightEmission = 1; tr.FaceCamera = true; tr.Enabled = false
			tr.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 1) })
			tr.WidthScale = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(1, 0.2) })
			tr.Parent = torso
			a.trail = tr
		end
		a.hair = {}
		for _, d in ipairs(a.model:GetDescendants()) do
			if d:IsA("BasePart") and d.Name:lower():find("hair") then
				table.insert(a.hair, { part = d, color = d.Color, material = d.Material })
			end
		end
	end
	-- map moves: real props of the set (kit buildings, cars) animated by the timeline - a tower
	-- topples, a shop caves in, a bus flips. Restored exactly at cleanup.
	self.mapMoves = {}
	for _, mm in ipairs(self.data.mapMoves or {}) do
		local m = self:_findProp(mm.asset, mm.near)
		if m then
			local orig = m:IsA("Model") and m:GetPivot() or m.CFrame
			local bcf, bsize
			if m:IsA("Model") then bcf, bsize = m:GetBoundingBox() else bcf, bsize = m.CFrame, m.Size end
			local base = bcf.Position - Vector3.new(0, bsize.Y / 2, 0)
			table.insert(self.mapMoves, { inst = m, orig = orig, base = base, keys = mm.keys })
		else
			warn("[Cutscene] map move: no " .. mm.asset .. " near " .. mm.near[1] .. "," .. mm.near[2])
		end
	end
	self.camera = workspace.CurrentCamera
	self.fired = {}
	self.handles = {}
	-- FACES: every expression an actor uses is its own Decal on its own head from the start, the
	-- inactive ones at 0.99 transparency; a swap only changes which one is opaque. Roblox streams a
	-- texture's resolution by its ON-SCREEN size, so the old warm-up (decals on a tiny hidden part)
	-- loaded every face at a tiny mip and each new expression came up blurry for a moment on the
	-- head (found in review). Drawn on the head all along, each one is already sharp.
	-- faceLayers[name] = true: the rig's own face stays on and each "expression" is an OVERLAY drawn
	-- over it (shadowed eyes, anger vein, sweat...); id "" means no overlay. For a face that comes as
	-- one fixed decal (a store or pack face) with generic mood marks layered on top.
	self.faceDecals = {}
	local layers = self.data.faceLayers or {}
	for name, a in pairs(self.actors) do
		local list = self.data.faces[name]
		if list and a.face then
			a.faceDecals = {}
			a.faceLayered = layers[name] or layers[name:match("^[^#]+")] or false
			for _, e in ipairs(list) do
				if e.id ~= "" and not a.faceDecals[e.id] then
					local d = a.face:Clone()
					d.Name = "FaceAlt"; d.Texture = e.id; d.Transparency = 0.99; d.ZIndex = a.faceLayered and 3 or 1
					d.Parent = a.face.Parent
					a.faceDecals[e.id] = d
					table.insert(self.faceDecals, d)
				end
			end
		end
	end
	if not self.preview then
		self:_buildGui()
		self:_buildEffects()
		self:_buildSounds()
		self:_preload()
		-- each cutscene lives in its own folder (ReplicatedStorage.Cutscenes.<Name>) with its own kit
		local ok, kit = pcall(function()
			local folder = opts.folder or script.Parent
			return require(folder:WaitForChild("VFXKit", 5))
		end)
		self.vfx = ok and kit or nil
		if not ok then warn("[Cutscene] VFXKit not available: " .. tostring(kit)) end
		-- roblox-vfx Studio kits (install_kits.lua): <folder>.Kits.<name> ModuleScripts and the
		-- templates their buildTemplate made in EDIT mode, <folder>.KitTemplates.<kit.NAME>
		self.kits, self.kitHandles, self.kitConns, self.kitBlooms = {}, {}, {}, {}
		-- kits may dim the world (Lighting.ExposureCompensation): cleanup puts back what the place had
		if #(self.data.kits or {}) > 0 then self.exposure0 = game:GetService("Lighting").ExposureCompensation end
		if #(self.data.kits or {}) > 0 and groupsReady() then
			for _, a in pairs(self.actors) do
				for _, d in ipairs(a.model:GetDescendants()) do if d:IsA("BasePart") then d.CollisionGroup = CAST_GROUP end end
			end
		end
		local folder = opts.folder or script.Parent
		for _, name in ipairs(self.data.kits or {}) do
			local mod = folder:FindFirstChild("Kits") and folder.Kits:FindFirstChild(name)
			local okK, k = pcall(function() return mod and require(mod) end)
			local tpl = okK and k and folder:FindFirstChild("KitTemplates") and folder.KitTemplates:FindFirstChild(k.NAME)
			if okK and k and tpl then
				self.kits[name] = { kit = k, template = tpl }
			else
				warn("[Cutscene] kit " .. name .. " not installed (run install_kits.lua): " .. tostring(okK and (k and "no template" or "no module") or k))
			end
		end
	end
	return self
end

function P:_kit(e)
	local rec = self.kits and self.kits[e.kit]
	if not rec then return end
	local K = rec.kit
	local caster = e.caster and self.actors[e.caster]
	local target = e.target and self.actors[e.target]
	-- origin: the ground point under the caster's root (or `at`), facing the target / face / yaw, -Z forward
	local ground
	if caster then
		ground = caster.model.HumanoidRootPart.Position - Vector3.new(0, 3, 0)
	else
		ground = self:_target(e.at)
	end
	local dir
	if e.face then
		dir = self:_target(e.face) - ground
	else
		dir = (self.rot * CFrame.Angles(0, rad(e.yaw or 0), 0)).LookVector
	end
	dir = Vector3.new(dir.X, 0, dir.Z)
	if dir.Magnitude < 1e-3 then dir = self.rot.LookVector end
	local origin = CFrame.lookAt(ground, ground + dir.Unit) * CFrame.Angles(0, rad(e.turn or 0), 0)
	local h = K.spawn(origin, rec.template, { screen = false })
	if groupsReady() then
		local function fx(d) if d:IsA("BasePart") then d.CollisionGroup = FX_GROUP end end
		for _, d in ipairs(h.folder:GetDescendants()) do fx(d) end
		table.insert(self.kitConns, h.folder.DescendantAdded:Connect(fx))
		table.insert(self.kitConns, workspace.ChildAdded:Connect(function(c)
			if c.Name == K.NAME .. "_Actors" then
				for _, d in ipairs(c:GetDescendants()) do fx(d) end
				table.insert(self.kitConns, c.DescendantAdded:Connect(fx))
			end
		end))
	end
	if caster then
		-- the kit's driver reads each Motor6D's C0 rotation as the joint's rest and writes
		-- Transform on top: put C0 back to rest first, or the cutscene's last pose doubles up
		for key, mo in pairs(caster.motors) do mo.C0 = caster.rest[key] end
		caster.kitUntil = e.t + (K.DURATION or e.dur or 3) + 0.7
		h.caster = caster.model
	end
	h.target = target and target.model or nil
	-- hits are the timeline's (sc.ragdoll / impact at the times fxkit() returned): only logged here
	h.onHit = function(ev) print(string.format("[Cutscene] kit %s hit (%s)", e.kit, tostring(ev.reaction))) end
	h.setFace = function() end   -- faces are the timeline's too
	-- world dims ("dim the world, not the effect"): relative to the exposure the scene has
	-- now (kits.py add patches the kit to read these), off with fxkit(dim=False)
	local Lighting = game:GetService("Lighting")
	h.exposureBase = Lighting.ExposureCompensation
	h.dim = e.dim ~= false
	local dur = K.DURATION or e.dur or 3
	local function alive() return table.find(self.kitHandles, h) ~= nil end
	if e.undim then
		-- the kit's last dim is not 0: ease back at its end, or the scene stays dark after the move
		task.delay(dur, function()
			if alive() then
				TweenService:Create(Lighting, TweenInfo.new(0.5, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut),
					{ ExposureCompensation = h.exposureBase }):Play()
			end
		end)
	end
	if e.bloom then
		-- the kit's own bloom (screen=false dropped it) instead of the place's for the move
		local b = Instance.new("BloomEffect")
		b.Name = "CutsceneKitBloom"
		for k, v in pairs(e.bloom) do pcall(function() b[k] = v end) end
		local off = {}
		for _, d in ipairs(Lighting:GetChildren()) do
			if d:IsA("BloomEffect") and d.Enabled and d.Name ~= "CutsceneKitBloom" then d.Enabled = false; table.insert(off, d) end
		end
		local cam = workspace.CurrentCamera
		if cam then
			for _, d in ipairs(cam:GetChildren()) do
				if d:IsA("BloomEffect") and d.Enabled then d.Enabled = false; table.insert(off, d) end
			end
		end
		b.Parent = Lighting
		local rec = { bloom = b, off = off }
		table.insert(self.kitBlooms, rec)
		task.delay(dur + 0.3, function()
			if not alive() or not rec.bloom then return end
			rec.bloom:Destroy(); rec.bloom = nil
			-- a later kit's bloom still playing keeps the place's blooms off until it ends
			local other
			for _, r in ipairs(self.kitBlooms) do if r.bloom then other = r end end
			if other then
				for _, d in ipairs(rec.off) do table.insert(other.off, d) end
			else
				for _, d in ipairs(rec.off) do if d.Parent then d.Enabled = true end end
			end
		end)
	end
	K.play(h)
	table.insert(self.kitHandles, h)
end

function P:_preload()
	local list = {}
	for _, id in ipairs(self.data.images or {}) do
		local d = Instance.new("Decal"); d.Texture = id; table.insert(list, d)
	end
	for _, s in pairs(self.sounds) do table.insert(list, s) end
	task.spawn(function() pcall(ContentProvider.PreloadAsync, ContentProvider, list) end)
end

function P:_buildSounds()
	self.sounds = {}
	local folder = Instance.new("Folder"); folder.Name = "CutsceneSounds"; folder.Parent = SoundService
	self.soundFolder = folder
	for name, s in pairs(self.data.sounds or {}) do
		local snd = Instance.new("Sound")
		snd.Name = name
		snd.SoundId = s.id
		snd.Volume = s.volume or 0.6
		snd.PlaybackSpeed = s.pitch or 1
		snd.Looped = s.looped or false
		-- s.start: seconds of leading silence to skip (a jumpscare's
		-- stings start up to ~0.x s into their files, so the scream landed after the face)
		snd:SetAttribute("Start", s.start or 0)
		snd.Parent = folder
		self.sounds[name] = snd
	end
end

function P:_buildEffects()
	local cam = self.camera
	self.cc = Instance.new("ColorCorrectionEffect"); self.cc.Name = "CutsceneGrade"; self.cc.Parent = cam
	self.dof = Instance.new("DepthOfFieldEffect"); self.dof.Name = "CutsceneDOF"
	self.dof.InFocusRadius = 8; self.dof.NearIntensity = 0; self.dof.FarIntensity = 0; self.dof.Parent = cam
end

function P:_buildGui()
	local pg = Players.LocalPlayer:WaitForChild("PlayerGui")
	local g = Instance.new("ScreenGui")
	g.Name = "CutsceneGui"; g.IgnoreGuiInset = true; g.ResetOnSpawn = false; g.DisplayOrder = 50
	g.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	g.Parent = pg
	self.gui = g
	local function frame(name, color, z)
		local f = Instance.new("Frame")
		f.Name = name; f.BorderSizePixel = 0; f.BackgroundColor3 = color; f.ZIndex = z
		f.Size = UDim2.fromScale(1, 1); f.BackgroundTransparency = 1; f.Parent = g
		return f
	end
	-- speed lines sit under the bars
	local sl = Instance.new("ImageLabel")
	sl.Name = "SpeedLines"; sl.BackgroundTransparency = 1; sl.Size = UDim2.fromScale(1, 1)
	sl.ScaleType = Enum.ScaleType.Stretch; sl.ImageTransparency = 1; sl.ZIndex = 5; sl.Parent = g
	self.speed = sl
	-- impact frame: plain background + a viewport holding silhouettes of the actors
	-- above the flash (30): a white flash fired on the same frame would otherwise wash it out
	local imp = frame("Impact", Color3.new(1, 1, 1), 34)
	imp.Visible = false; imp.BackgroundTransparency = 0
	local vp = Instance.new("ViewportFrame")
	vp.Size = UDim2.fromScale(1, 1); vp.BackgroundTransparency = 1; vp.ZIndex = 36; vp.Parent = imp
	vp.LightColor = Color3.new(0, 0, 0); vp.LightDirection = Vector3.new(0, -1, 0)
	local wm = Instance.new("WorldModel"); wm.Parent = vp
	local vcam = Instance.new("Camera"); vcam.Parent = vp; vp.CurrentCamera = vcam
	local lines = Instance.new("ImageLabel")
	lines.Name = "Lines"; lines.BackgroundTransparency = 1; lines.Size = UDim2.fromScale(1, 1)
	lines.ZIndex = 35; lines.ImageTransparency = 0.15; lines.Parent = imp
	self.impact = { frame = imp, vp = vp, wm = wm, cam = vcam, lines = lines, active = nil }
	self.flash = frame("Flash", Color3.new(1, 1, 1), 30)
	-- letterbox bars
	self.barTop = frame("BarTop", Color3.new(0, 0, 0), 40); self.barTop.BackgroundTransparency = 0
	self.barBot = frame("BarBottom", Color3.new(0, 0, 0), 40); self.barBot.BackgroundTransparency = 0
	self.barBot.AnchorPoint = Vector2.new(0, 1); self.barBot.Position = UDim2.fromScale(0, 1)
	self.barTop.Size = UDim2.fromScale(1, 0); self.barBot.Size = UDim2.fromScale(1, 0)
	-- name card
	local card = Instance.new("TextLabel")
	card.Name = "Card"; card.BackgroundTransparency = 1; card.ZIndex = 45
	card.Font = Enum.Font.GothamBlack; card.TextScaled = true; card.TextColor3 = Color3.new(1, 1, 1)
	card.TextStrokeTransparency = 0.2; card.TextTransparency = 1; card.TextStrokeColor3 = Color3.new(0, 0, 0)
	card.Size = UDim2.fromScale(0.42, 0.08); card.Parent = g
	local sub = card:Clone(); sub.Name = "Sub"; sub.Font = Enum.Font.GothamMedium; sub.Parent = g
	sub.Size = UDim2.fromScale(0.3, 0.04)
	self.card, self.cardSub = card, sub
	local subt = Instance.new("TextLabel")
	subt.Name = "Subtitle"; subt.BackgroundTransparency = 1; subt.ZIndex = 46
	subt.Font = Enum.Font.GothamBold; subt.TextScaled = true; subt.TextColor3 = Color3.new(1, 1, 1)
	subt.TextStrokeColor3 = Color3.new(0, 0, 0); subt.TextStrokeTransparency = 0.3; subt.TextTransparency = 1
	subt.AnchorPoint = Vector2.new(0.5, 1); subt.Position = UDim2.fromScale(0.5, 0.855); subt.Size = UDim2.fromScale(0.7, 0.045)
	subt.RichText = true; subt.Parent = g
	self.subtitle = subt
	-- skip
	local skip = Instance.new("TextButton")
	skip.Name = "Skip"; skip.Text = "SKIP  >>"; skip.Font = Enum.Font.GothamBold; skip.TextSize = 16
	skip.TextColor3 = Color3.new(1, 1, 1); skip.BackgroundColor3 = Color3.new(0, 0, 0); skip.BackgroundTransparency = 0.45
	skip.AnchorPoint = Vector2.new(1, 1); skip.Position = UDim2.new(1, -18, 1, -18); skip.Size = UDim2.fromOffset(110, 34)
	skip.ZIndex = 60; skip.AutoButtonColor = true; skip.Parent = g
	-- capture mode (workspace attribute CutsceneCapture = true): no SKIP button on a recording
	if workspace:GetAttribute("CutsceneCapture") then skip.Visible = false end
	local corner = Instance.new("UICorner"); corner.CornerRadius = UDim.new(0, 6); corner.Parent = skip
	skip.Activated:Connect(function() self.skipRequested = true end)
	-- warm-up: an image only starts downloading once something displays it, so the first
	-- speed-line burst came up blank. Hold every overlay image in a near-invisible label.
	local warm = Instance.new("Frame")
	warm.Name = "Warm"; warm.BackgroundTransparency = 1; warm.Size = UDim2.fromOffset(4, 4); warm.Parent = g
	for _, set in pairs(self.data.lineImages) do
		for _, id in ipairs(set) do
			local il = Instance.new("ImageLabel")
			il.Image = id; il.ImageTransparency = 0.98; il.BackgroundTransparency = 1
			il.Size = UDim2.fromOffset(2, 2); il.Parent = warm
		end
	end
end

---------------------------------------------------------------------------- evaluation

function P:_part(actorName, partName)
	local a = self.actors[actorName]
	if not a then return nil end
	if partName == "Head" then
		-- fan rigs often rename the head (hhead); fall back to the stock name
		return a.model:FindFirstChild("hhead") or a.model:FindFirstChild("Head")
	end
	return a.model:FindFirstChild(PART_ALIAS[partName] or partName, true)
end

-- target spec -> world position. {x,y,z} is relative to the scene origin;
-- {a=actor, p=part, o={...}} world offset; {a=..., p=..., l={...}} offset in the part's axes.
function P:_target(spec)
	if spec.prop then
		local pr = self.propByName and self.propByName[spec.prop]
		local base = pr and pr.part.Position or self.origin
		return base + (spec.o and v3(spec.o) or Vector3.zero)
	end
	if spec.a then
		local part = self:_part(spec.a, spec.p or "Root")
		if not part then return self.origin end
		if spec.l then return (part.CFrame * CFrame.new(v3(spec.l))).Position end
		return part.Position + (spec.o and v3(spec.o) or Vector3.zero)
	end
	return self.origin + self.rot * v3(spec)
end

function P:_poseActor(name, a, t)
	local track = self.data.actors[name]
	if a.kitUntil then
		-- a roblox-vfx kit is playing its move on this body (fxkit caster=): only faces follow the track
		if t < a.kitUntil then self:_actorFace(name, a, t); return end
		a.kitUntil = nil
	end
	if a.ragdoll then   -- physics owns the body now: only visibility and faces still follow the track
		local r0, r1, rf = segment(track.keys, t)
		local hid = r0 and (r0.hide == true) and (rf < 1 or r1.hide == true) or false
		if hid ~= a.hidden then
			a.hidden = hid
			for _, d in ipairs(a.model:GetDescendants()) do
				if (d:IsA("BasePart") and d.Name ~= "HumanoidRootPart") or d:IsA("Decal") then d.LocalTransparencyModifier = hid and 1 or 0 end
			end
		end
		self:_actorFace(name, a, t)
		return
	end
	local k0, k1, f = segment(track.keys, t)
	if not k0 then return end
	local pos = v3(k0.pos):Lerp(v3(k1.pos), f)
	local yaw = lerpAngle(k0.yaw, k1.yaw, f)
	local pitch = lerp(k0.pitch or 0, k1.pitch or 0, f)
	local roll = lerp(k0.roll or 0, k1.roll or 0, f)
	local root = CFrame.new(self.origin + self.rot * pos + Vector3.new(0, 3, 0))
		* CFrame.Angles(0, rad(yaw + self.yawOff), 0) * CFrame.Angles(rad(pitch), 0, rad(roll))
	a.model.HumanoidRootPart.CFrame = root
	-- a key's pose is either a table or the NAME of a pose in data.poseLib (stored once: a looped
	-- keyframe cycle repeats the same handful of poses hundreds of times)
	local lib = self.data.poseLib or {}
	local P0 = type(k0.pose) == "string" and lib[k0.pose] or k0.pose
	local P1 = type(k1.pose) == "string" and lib[k1.pose] or k1.pose
	for key, mo in pairs(a.motors) do
		local p0, p1 = P0[key], P1[key]
		if p0 and p1 then
			local x, y, z = lerp(p0[1], p1[1], f), lerp(p0[2], p1[2], f), lerp(p0[3], p1[3], f)
			if JOINTS[key][3] then y, z = -y, -z end
			local rest = a.rest[key]
			mo.C0 = CFrame.new(rest.Position) * CFrame.Angles(rad(x), rad(y), rad(z)) * rest.Rotation
		end
	end
	self:_stretchLimb(name, a, t)
	local hidden = (k0.hide == true) and (f < 1 or k1.hide == true)
	if hidden ~= a.hidden then
		a.hidden = hidden
		for _, d in ipairs(a.model:GetDescendants()) do
			if d:IsA("BasePart") and d.Name ~= "HumanoidRootPart" then d.LocalTransparencyModifier = hidden and 1 or 0 end
			if d:IsA("Decal") then d.LocalTransparencyModifier = hidden and 1 or 0 end
		end
	end
	self:_actorFace(name, a, t)
end

-- A REAL stretched limb (rubber arms): the actor's own arm part is lengthened and aimed from the
-- shoulder at a target, so the sleeve, skin and hand all stretch with it. The first version drew a
-- separate skin-coloured bar from the hand, which read as a broken elbow (the real
-- arm pointing one way, the "stretch" bending off another). Segment: {t0, t1, limb, target, shoot,
-- retract}: the arm shoots out to full length over `shoot` s, holds aimed at the (live) target,
-- and snaps back over the last `retract` s. The limb's pose angles are overridden while it runs.
local LIMB = { RS = "Right Arm", LS = "Left Arm" }
function P:_stretchLimb(name, a, t)
	local segs = (self.data.stretch or {})[name]
	if not segs then return end
	local active
	for _, s in ipairs(segs) do
		if t >= s.t0 and t <= s.t1 then active = s; break end
	end
	a.stretchRest = a.stretchRest or {}
	for key, partName in pairs(LIMB) do
		local mo, arm = a.motors[key], a.model:FindFirstChild(partName)
		if mo and arm then
			local rest = a.stretchRest[key]
			if not rest then
				rest = { size = arm.Size, c1 = mo.C1 }
				a.stretchRest[key] = rest
			end
			if active and active.limb == key then
				local torso = mo.Part0
				local jw = torso.CFrame * a.rest[key].Position              -- the shoulder pivot in the world
				local tgt = self:_target(active.target)
				local d = tgt - jw
				local dist = d.Magnitude
				if dist > 0.05 then
					local dir = d / dist
					local u0 = (t - active.t0) / math.max(active.shoot or 0.08, 1e-3)
					local u1 = (active.t1 - t) / math.max(active.retract or 0.12, 1e-3)
					local e = math.clamp(math.min(u0, u1), 0, 1)
					e = 1 - (1 - e) * (1 - e)                                 -- ease out: snaps out, snaps back
					local restLen = rest.size.Y
					local L = restLen + (math.max(restLen, dist + 0.5) - restLen) * e
					local y = -dir                                            -- the arm hangs along its -Y
					local x = dir:Cross(torso.CFrame.LookVector)
					if x.Magnitude < 1e-3 then x = torso.CFrame.RightVector end
					x = x.Unit
					local z = x:Cross(y)
					local c1 = CFrame.new(rest.c1.Position.X, L / 2 - (restLen / 2 - rest.c1.Position.Y), rest.c1.Position.Z)
						* rest.c1.Rotation
					local basis = CFrame.fromMatrix(Vector3.zero, x, y, z)
					local armCF = basis + (jw - basis:VectorToWorldSpace(c1.Position))
					arm.Size = Vector3.new(rest.size.X, L, rest.size.Z)
					mo.C1 = c1
					mo.C0 = torso.CFrame:Inverse() * armCF * c1
					a.stretching = true
				end
			elseif a.stretching then
				arm.Size = rest.size
				mo.C1 = rest.c1
			end
		end
	end
	if not active then a.stretching = false end
end

function P:_actorFace(name, a, t)
	local faces = self.data.faces[name]
	if faces and a.faceDecals then
		local e = lastAtOrBefore(faces, t)
		if e and a.faceActive ~= e.id then
			local prev = a.faceActive and a.faceDecals[a.faceActive]
			if prev then prev.Transparency = 0.99; prev.ZIndex = a.faceLayered and 3 or 1 end
			local d = a.faceDecals[e.id]
			if d then d.Transparency = 0; d.ZIndex = a.faceLayered and 3 or 2 end
			-- whole-face swaps hide the rig's own face; id "" brings it back
			if not a.faceLayered then a.face.Transparency = d and 1 or 0 end
			a.faceActive = e.id
		end
	end
end

function P:_shot(t)
	for i, s in ipairs(self.data.camera) do
		if t >= s.t0 and t < s.t1 then return s, i end
	end
	return self.data.camera[#self.data.camera], #self.data.camera
end

-- a shot's camera at t, before shake and cut offsets
function P:_camRaw(shot, t)
	local k0, k1, f = segment(shot.keys, t)
	local pos = self:_target(k0.pos):Lerp(self:_target(k1.pos), f)
	local look = self:_target(k0.look):Lerp(self:_target(k1.look), f)
	local fov = lerp(k0.fov, k1.fov, f)
	local roll = lerp(k0.roll or 0, k1.roll or 0, f)
	return CFrame.lookAt(pos, look) * CFrame.Angles(0, 0, rad(roll)), fov, look, pos, k0, k1, f
end

-- the visible actor PART (torso or head) nearest a point: the thing a shot is framed on. A close-up
-- is framed on the head, so a cut into one must collocate the head, not the torso (take 7: anchoring
-- on the torso opened every close-up on the chest and then panned up to the face).
function P:_subjectNear(point)
	local best, bd, ba
	for _, a in pairs(self.actors) do
		if not a.hidden then
			for _, nm in ipairs({ "Torso", "hhead", "Head" }) do
				local part = a.model:FindFirstChild(nm)
				if part then
					local d = (part.Position - point).Magnitude
					if not bd or d < bd then best, bd, ba = part, d, a end
				end
			end
		end
	end
	return best, ba
end

local function viewAspect()
	local vs = workspace.CurrentCamera.ViewportSize
	return (vs.Y > 1) and vs.X / vs.Y or 16 / 9
end
local function smooth(u) u = math.clamp(u, 0, 1); return u * u * (3 - 2 * u) end

-- CUT CONTINUITY (review note: "it just cuts between camera angles... it looks like characters teleport").
-- Measured: across 55 cuts the subject's screen position jumped a median 0.31 screen widths
-- (worst 8), so the eye had to search the new frame. Film editors keep the point of interest in the
-- same screen area across a cut (Murch's eye trace; eye-tracking studies find gaze re-finds a
-- collocated subject faster), and anime layouts place characters so their screen position carries.
-- Two engine tools:
--   cutMatch  the incoming shot OPENS with its subject exactly where the outgoing subject was on
--             screen, then glides into the authored framing over `dur` s (an operator re-framing).
--   whips     a matched whip pan: the outgoing shot rips sideways in its last `dur` s, the incoming
--             one arrives from the same direction, so the cut sits inside the motion (and its speed
--             lines); used where the angle change is too big for a collocated cut.
function P:_cutOffset(shot, si, t)
	local yaw, pitch = 0, 0
	-- whips (they replace the match on the cut they sit on)
	local whipped = false
	for _, w in ipairs(self.data.whips or {}) do
		local d, deg = w.dur or 0.14, rad(w.deg or 38)
		if t >= w.t - d and t < w.t then
			yaw += (w.dir or 1) * deg * (smooth((t - (w.t - d)) / d) ^ 1.6)
		elseif t >= w.t and t < w.t + d then
			yaw -= (w.dir or 1) * deg * (1 - smooth((t - w.t) / d)) ^ 1.6
		end
		if math.abs(shot.t0 - w.t) < 1e-3 then whipped = true end
	end
	local cm = self.data.cutMatch
	if cm and not whipped and si > 1 and not shot.nomatch then
		local dur = shot.matchDur or cm.dur or 0.5
		if t < shot.t0 + dur then
			self.matchCache = self.matchCache or {}
			local m = self.matchCache[si]
			if not m then
				m = { yaw = 0, pitch = 0 }
				local prev = self.data.camera[si - 1]
				local pcf, pfov, plook = self:_camRaw(prev, shot.t0 - 1e-3)
				local ccf, cfov, clook = self:_camRaw(shot, shot.t0)
				-- the anchor PART comes from the incoming framing (head for a close-up, torso otherwise);
				-- when the same actor carries both shots the outgoing side measures that same part, so a
				-- torso is never matched to a head (that mismatch threw cuts 28.2 and 51.7 off). If that
				-- part is off the outgoing frame (a close-up hides the torso) the part the outgoing shot
				-- WAS framed on is used on both sides; if the subject is not in the outgoing frame at all,
				-- the eye is on the outgoing look point, so the incoming subject opens where that was.
				local asp = viewAspect()
				local function onScreen(cf, fov, pos)
					local d = cf:PointToObjectSpace(pos)
					if d.Z >= -0.5 then return nil end
					local tv = math.tan(rad(fov) / 2)
					local u, v = (d.X / -d.Z) / (tv * asp), (d.Y / -d.Z) / tv
					if math.abs(u) > 1 or math.abs(v) > 1 then return nil end
					return u, v
				end
				local sn, an = self:_subjectNear(clook)
				local so, ao = self:_subjectNear(plook)
				local u, v, anchor
				if sn and so then
					local same = (ao == an)
					local first = same and sn or (ao.model:FindFirstChild(sn.Name) or so)
					u, v = onScreen(pcf, pfov, first.Position)
					if u then anchor = sn
					else
						u, v = onScreen(pcf, pfov, so.Position)
						if u then anchor = same and so or (an.model:FindFirstChild(so.Name) or sn)
						else u, v = onScreen(pcf, pfov, plook); anchor = sn end
					end
				end
				if u and anchor then
					local e = ccf:PointToObjectSpace(anchor.Position)
					if e.Z < -0.5 then
						local cv, ch = math.tan(rad(cfov) / 2), math.tan(rad(cfov) / 2) * asp
						local axT, ayT = math.atan(u * ch), math.atan(v * cv)
						local axC, ayC = math.atan2(e.X, -e.Z), math.atan2(e.Y, -e.Z)
						local lim = rad(cm.max or 22)
						m.yaw = math.clamp(axT - axC, -lim, lim)
						m.pitch = math.clamp(ayC - ayT, -lim, lim)
						m.anchor = anchor
					end
				end
				self.matchCache[si] = m
			end
			local w = 1 - smooth((t - shot.t0) / dur)
			yaw += m.yaw * w
			pitch += m.pitch * w
		end
	end
	if yaw == 0 and pitch == 0 then return CFrame.identity end
	return CFrame.Angles(0, yaw, 0) * CFrame.Angles(pitch, 0, 0)
end

function P:_shake(t)
	local rx, ry, rz = 0, 0, 0
	for i, s in ipairs(self.data.shakes) do
		local u = (t - s.t) / s.dur
		if u >= 0 and u <= 1 then
			local amp = rad(s.amp) * (s.hold and 1 or (1 - u) ^ 2)   -- hold: handheld drift, no decay
			local fq = s.freq or 22
			local n1, n2 = noise(t * fq, i * 7.1), noise(t * fq, i * 13.7 + 50)
			if s.axis == "h" then ry += n1 * amp; rz += n2 * amp * 0.3
			elseif s.axis == "v" then rx += n1 * amp; rz += n2 * amp * 0.3
			else rx += n1 * amp; ry += n2 * amp; rz += noise(t * fq, i * 3.3 + 90) * amp * 0.5 end
		end
	end
	return CFrame.Angles(rx, ry, rz)
end

function P:evaluate(t)
	for name, a in pairs(self.actors) do self:_poseActor(name, a, t) end
	for _, pr in ipairs(self.props) do
		local k0, k1, f = segment(pr.keys, t)
		local first, last = pr.keys[1], pr.keys[#pr.keys]
		local visible = t >= first.t - 0.001 and not (last.hide and t >= last.t)
		local pos = self:_target(k0.pos):Lerp(self:_target(k1.pos), f)
		local cf
		if k0.look then
			local look = self:_target(k0.look):Lerp(self:_target(k1.look or k0.look), f)
			cf = CFrame.lookAt(pos, look) * CFrame.Angles(0, math.pi / 2, 0) -- Cylinder axis (X) along the look
		else
			local r0, r1 = k0.rot or { 0, 0, 0 }, k1.rot or k0.rot or { 0, 0, 0 }
			cf = CFrame.new(pos) * CFrame.Angles(rad(lerp(r0[1], r1[1], f)), rad(lerp(r0[2], r1[2], f)), rad(lerp(r0[3], r1[3], f)))
		end
		pr.part.CFrame = cf
		if k0.size then pr.part.Size = v3(k0.size):Lerp(v3(k1.size or k0.size), f) end
		local alpha = lerp(k0.alpha or 0, k1.alpha or k0.alpha or 0, f)
		pr.part.Transparency = visible and alpha or 1
		if k0.color then pr.part.Color = c3(k0.color):Lerp(c3(k1.color or k0.color), f) end
	end
	for _, b in ipairs(self.beams) do self:_beam(b, t) end
	for _, mm in ipairs(self.mapMoves) do
		local k0, k1, f = segment(mm.keys, t)
		local dp = v3(k0.dpos):Lerp(v3(k1.dpos), f)
		local r0, r1 = k0.drot, k1.drot
		local R = CFrame.Angles(rad(lerp(r0[1], r1[1], f)), rad(lerp(r0[2], r1[2], f)), rad(lerp(r0[3], r1[3], f)))
		-- rotate about the prop's base centre, in world axes, then offset
		local cf = CFrame.new(mm.base + dp) * R * CFrame.new(-mm.base) * mm.orig
		if mm.inst:IsA("Model") then mm.inst:PivotTo(cf) else mm.inst.CFrame = cf end
	end
	for name, a in pairs(self.actors) do self:_looks(name, a, t) end
	-- camera
	local shot, si = self:_shot(t)
	local base, fov, look, pos, k0, k1, f = self:_camRaw(shot, t)
	local cf = base * self:_cutOffset(shot, si, t) * self:_shake(t)
	self.cameraCFrame, self.cameraFov, self.cameraLook, self.shotName = cf, fov, look, shot.name
	if self.preview then return end
	local cam = self.camera
	cam.CFrame = cf
	cam.FieldOfView = fov
	cam.Focus = CFrame.new(look)
	-- depth of field: focus on the look target, blur from the shot keys
	local blur = lerp(k0.blur or 0, k1.blur or 0, f)
	self.dof.FocusDistance = (look - pos).Magnitude
	self.dof.FarIntensity = blur
	self.dof.Enabled = blur > 0.01
	self:_env(t)
	self:_grade(t)
	self:_gui(t)
end

function P:_beam(b, t)
	local d = b.def
	local on = t >= d.t0 and t <= d.t1
	if not on then
		b.outer.Transparency, b.core.Transparency, b.head.Transparency = 1, 1, 1
		return
	end
	local k0, k1, f = segment(d.keys, t)
	local frac = lerp(k0.frac, k1.frac, f)
	local r = lerp(k0.r, k1.r, f)
	local alpha = lerp(k0.a or 0, k1.a or 0, f)
	local from, to = self:_target(d.from), self:_target(d.to)
	local tip = from:Lerp(to, clamp(frac, 0, 1))
	local len = (tip - from).Magnitude
	if len < 0.05 then
		b.outer.Transparency, b.core.Transparency = 1, 1
	else
		-- a little shimmer in the radius reads as raw energy rather than a pipe
		local wob = 1 + 0.06 * math.sin(t * 61) + 0.04 * math.sin(t * 37)
		local cf = CFrame.lookAt(from:Lerp(tip, 0.5), tip) * CFrame.Angles(0, math.pi / 2, 0)
		b.outer.CFrame, b.core.CFrame = cf, cf
		b.outer.Size = Vector3.new(len, r * 2 * wob, r * 2 * wob)
		b.core.Size = Vector3.new(len, r * 1.1, r * 1.1)
		b.outer.Transparency, b.core.Transparency = 0.25 + alpha * 0.75, alpha
	end
	local hr = r * (d.headScale or 1.6) * (1 + 0.08 * math.sin(t * 47))
	b.head.CFrame = CFrame.new(tip); b.head.Size = Vector3.new(hr * 2, hr * 2, hr * 2)
	b.head.Transparency = 0.15 + alpha * 0.85
end

function P:_looks(name, a, t)
	local list = (self.data.looks or {})[name]
	if list then
		local e = lastAtOrBefore(list, t)
		local key = e and e.hair and table.concat(e.hair, ",") or "base"
		if key ~= a.lookKey then
			a.lookKey = key
			for _, h in ipairs(a.hair) do
				if e and e.hair then
					h.part.Color = c3(e.hair); h.part.Material = Enum.Material.SmoothPlastic
					if h.part:IsA("MeshPart") then h.part.TextureID = "" end
				else
					h.part.Color = h.color; h.part.Material = h.material
				end
			end
		end
	end
	local trails = (self.data.trails or {})[name]
	if trails and a.trail then
		local e = lastAtOrBefore(trails, t)
		local on = e and e.on and not a.hidden
		a.trail.Enabled = on and true or false
		if e and e.color then a.trail.Color = ColorSequence.new(c3(e.color)) end
	end
end

function P:_env(t)
	local list = self.data.env
	if not list or #list == 0 then return end
	local e = lastAtOrBefore(list, t)
	if not e or e.preset == self.envName then return end
	self.envName = e.preset
	local p = self.data.envPresets[e.preset]
	local L = game:GetService("Lighting")
	if not self.envSaved then
		self.envSaved = { lighting = {}, atm = {}, sky = {} }
		for _, k in ipairs({ "ClockTime", "Brightness", "Ambient", "OutdoorAmbient", "ExposureCompensation", "FogEnd", "FogColor" }) do
			self.envSaved.lighting[k] = L[k]
		end
		local atm, sky = L:FindFirstChildOfClass("Atmosphere"), L:FindFirstChildOfClass("Sky")
		self.atm, self.sky = atm, sky
		if atm then for _, k in ipairs({ "Density", "Offset", "Color", "Decay", "Glare", "Haze" }) do self.envSaved.atm[k] = atm[k] end end
		if sky then for _, k in ipairs({ "StarCount", "CelestialBodiesShown", "SunAngularSize", "MoonAngularSize" }) do self.envSaved.sky[k] = sky[k] end end
	end
	local function apply(inst, tbl)
		if not inst or not tbl then return end
		for k, v in pairs(tbl) do
			local val = v
			if type(v) == "table" then val = c3(v) end
			pcall(function() inst[k] = val end)
		end
	end
	if p.terrain and not self.envSaved.terrain then
		local T = workspace.Terrain
		self.envSaved.terrain = { WaterColor = T.WaterColor, WaterTransparency = T.WaterTransparency,
			WaterReflectance = T.WaterReflectance }
	end
	apply(L, p.lighting); apply(self.atm, p.atmosphere); apply(self.sky, p.sky); apply(workspace.Terrain, p.terrain)
end

function P:_restoreEnv()
	if not self.envSaved then return end
	local L = game:GetService("Lighting")
	for k, v in pairs(self.envSaved.lighting) do pcall(function() L[k] = v end) end
	if self.atm then for k, v in pairs(self.envSaved.atm) do pcall(function() self.atm[k] = v end) end end
	if self.sky then for k, v in pairs(self.envSaved.sky) do pcall(function() self.sky[k] = v end) end end
	for k, v in pairs(self.envSaved.terrain or {}) do pcall(function() workspace.Terrain[k] = v end) end
	self.envSaved = nil
end

function P:_grade(t)
	local k0, k1, f = segment(self.data.grade, t)
	if not k0 then return end
	self.cc.Brightness = lerp(k0.b, k1.b, f)
	self.cc.Contrast = lerp(k0.c, k1.c, f)
	self.cc.Saturation = lerp(k0.s, k1.s, f)
	self.cc.TintColor = c3(k0.tint):Lerp(c3(k1.tint), f)
end

local BAR = (1 - (16 / 9) / 2.39) / 2

function P:_gui(t)
	-- letterbox
	local lb = 0
	for _, s in ipairs(self.data.letterbox) do
		if t >= s.t0 - 0.01 and t <= s.t1 + 0.5 then
			lb = math.max(lb, clamp((t - s.t0) / 0.45, 0, 1) * clamp((s.t1 + 0.45 - t) / 0.45, 0, 1))
		end
	end
	local h = BAR * EASE.inout(lb)
	self.barTop.Size = UDim2.fromScale(1, h); self.barBot.Size = UDim2.fromScale(1, h)
	-- flashes (white or any colour), additive in alpha
	local alpha, col = 0, Color3.new(1, 1, 1)
	for _, s in ipairs(self.data.flashes) do
		local u = (t - s.t) / s.dur
		if u >= 0 and u <= 1 then
			-- "hold": the full peak for the whole span - a HARD cut to a colour, timed by the scene's
			-- own clock (a controller timer for a jumpscare's black
			-- started before the preload wait and landed early, cutting the face off)
			local a = if s.shape == "hold" then s.peak elseif s.shape == "in" then s.peak * u else s.peak * (1 - u) ^ 1.6
			if a > alpha then alpha, col = a, c3(s.color or { 255, 255, 255 }) end
		end
	end
	self.flash.BackgroundTransparency = 1 - alpha
	self.flash.BackgroundColor3 = col
	-- speed lines flip between textures every two frames (30 Hz)
	local sl = nil
	for _, s in ipairs(self.data.speedlines) do
		if t >= s.t and t < s.t + s.dur then sl = s end
	end
	if sl then
		local frames = self.data.lineImages[sl.kind]
		self.speed.Image = frames[(floor(t * 30) % #frames) + 1]
		self.speed.ImageTransparency = sl.alpha or 0.25
		self.speed.ImageColor3 = c3(sl.color or { 255, 255, 255 })
	else
		self.speed.ImageTransparency = 1
	end
	-- impact frames
	local imp = nil
	for _, s in ipairs(self.data.impacts) do
		if t >= s.t and t < s.t + s.dur then imp = s end
	end
	self:_impact(imp, t)
	-- subtitles
	local st = nil
	for _, s in ipairs(self.data.subs or {}) do
		if t >= s.t0 and t < s.t1 then st = s end
	end
	if st then
		local u = clamp((t - st.t0) / 0.15, 0, 1) * clamp((st.t1 - t) / 0.15, 0, 1)
		self.subtitle.Text = st.who and string.format('<font color="#%s">%s:</font> %s', st.color or "FFD24A", st.who, st.text) or st.text
		self.subtitle.TextTransparency, self.subtitle.TextStrokeTransparency = 1 - u, 1 - u * 0.7
	else
		self.subtitle.TextTransparency, self.subtitle.TextStrokeTransparency = 1, 1
	end
	-- name cards
	local card = nil
	for _, c in ipairs(self.data.cards) do
		if t >= c.t0 and t < c.t1 then card = c end
	end
	if card then
		local u = clamp((t - card.t0) / 0.3, 0, 1) * clamp((card.t1 - t) / 0.3, 0, 1)
		local x = card.side == "left" and 0.05 or 0.53
		self.card.Text, self.cardSub.Text = card.text, card.sub or ""
		self.card.TextXAlignment = card.side == "left" and Enum.TextXAlignment.Left or Enum.TextXAlignment.Right
		self.cardSub.TextXAlignment = self.card.TextXAlignment
		self.card.Position = UDim2.fromScale(x + (1 - u) * (card.side == "left" and -0.05 or 0.05), 0.68)
		self.cardSub.Position = UDim2.fromScale(card.side == "left" and x or x + 0.12, 0.765)
		self.card.TextTransparency, self.cardSub.TextTransparency = 1 - u, 1 - u
		self.card.TextStrokeTransparency, self.cardSub.TextStrokeTransparency = 1 - u * 0.8, 1 - u * 0.8
	else
		self.card.TextTransparency, self.cardSub.TextTransparency = 1, 1
		self.card.TextStrokeTransparency, self.cardSub.TextStrokeTransparency = 1, 1
	end
end

function P:_impact(s, t)
	local I = self.impact
	if not s then
		if I.active then I.active = nil; I.wm:ClearAllChildren(); I.frame.Visible = false end
		return
	end
	-- style flips halfway through when the style list has two entries ("wb" then "bw")
	local styles = s.styles or { "wb" }
	local idx = math.min(#styles, floor((t - s.t) / s.dur * #styles) + 1)
	local style = styles[idx]
	if I.active ~= s then
		I.active = s
		I.wm:ClearAllChildren()
		for _, a in pairs(self.actors) do
			if not a.hidden then
				local c = a.model:Clone()
				for _, d in ipairs(c:GetDescendants()) do
					if d:IsA("Decal") or d:IsA("Texture") or d:IsA("Clothing") or d:IsA("SurfaceAppearance")
						or d:IsA("ParticleEmitter") or d:IsA("Light") or d:IsA("Beam") or d:IsA("Trail") then
						d:Destroy()
					elseif d:IsA("MeshPart") then
						d.TextureID = ""
					elseif d:IsA("SpecialMesh") then
						d.TextureId = ""
					end
				end
				c.Parent = I.wm
			end
		end
		I.cam.CFrame = self.camera.CFrame
		I.cam.FieldOfView = self.camera.FieldOfView
	end
	local fg = style == "wb" and Color3.new(0, 0, 0) or (style == "red" and Color3.fromRGB(20, 0, 0) or Color3.new(1, 1, 1))
	local bg = style == "wb" and Color3.new(1, 1, 1) or (style == "red" and Color3.fromRGB(230, 30, 40) or Color3.new(0, 0, 0))
	for _, d in ipairs(I.wm:GetDescendants()) do
		if d:IsA("BasePart") then d.Color = fg; d.Material = Enum.Material.SmoothPlastic end
	end
	I.vp.Ambient = fg
	I.frame.BackgroundColor3 = bg
	I.lines.Image = self.data.lineImages.radial[(floor(t * 60) % #self.data.lineImages.radial) + 1]
	I.lines.ImageColor3 = fg
	I.frame.Visible = true
end

---------------------------------------------------------------------------- events

function P:_fire(e)
	if e.kind == "sfx" then
		local s = self.sounds[e.name]
		if s then
			local c = s:Clone()
			if e.volume then c.Volume = e.volume end
			if e.pitch then c.PlaybackSpeed = e.pitch end
			c.Parent = self.soundFolder
			local start = e.start or c:GetAttribute("Start") or 0
			if start > 0 then c.TimePosition = start end
			c:Play()
			if not c.Looped then
				task.delay(e.stop or 8, function() c:Destroy() end)
			else
				self.handles["snd:" .. (e.id or e.name)] = c
			end
		end
	elseif e.kind == "sfxstop" then
		local c = self.handles["snd:" .. e.id]
		if c then c:Destroy(); self.handles["snd:" .. e.id] = nil end
	elseif e.kind == "kit" then
		self:_kit(e)
	elseif e.kind == "vfx" then
		if not self.vfx then return end
		local id = e.id or e.name
		local h = self.handles[id]
		if e.action == "off" then
			if h then h.setEnabled(false); task.delay(e.linger or 1.5, function() h.destroy() end); self.handles[id] = nil end
			return
		end
		-- A one-shot burst with no id gets its OWN holder at its own point, is switched off right
		-- after it fires and is removed a few seconds later. Before this, every burst of the same
		-- effect reused the first one's holder (later hits emitted at the FIRST hit's position)
		-- and recipe layers left continuous kept streaming for the rest of the cutscene: a mint
		-- hit ring from 30.9 s washed a close shot at 32.6 s cyan (found by probing the live client).
		local oneShot = e.action ~= "on" and e.id == nil
		if oneShot then h = nil end
		if not h then
			local part
			if e.a then part = self:_part(e.a, e.p or "Root")
			else
				part = Instance.new("Part")
				part.Anchored = true; part.CanCollide = false; part.CanQuery = false; part.Transparency = 1
				part.Size = Vector3.new(1, 1, 1); part.CFrame = CFrame.new(self:_target(e.at)); part.Parent = self.live
			end
			local ok, res = pcall(self.vfx.build, e.name, part, {
				scale = e.scale, tint = e.tint and c3(e.tint) or nil, offset = e.offset and v3(e.offset) or nil,
				suffix = id, lifetime_mul = e.life, rate_mul = e.rate,
			})
			if not ok then warn("[Cutscene] vfx " .. e.name .. ": " .. tostring(res)); return end
			h = res
			if oneShot then
				h.emit(e.mult or 1)
				h.setEnabled(false)
				local holder = (not e.a) and part or nil
				task.delay(e.linger or 5, function()   -- long enough for dust to finish
					pcall(h.destroy)
					if holder then holder:Destroy() end
				end)
				return
			end
			self.handles[id] = h
		end
		if e.action == "emit" then h.emit(e.mult or 1) else h.setEnabled(true) end
	elseif e.kind == "light" then
		local id = "light:" .. e.id
		if e.action == "off" then
			local l = self.handles[id]
			if l then
				if l.Parent and l.Parent.Name == "CutsceneLight" then l.Parent:Destroy() else l:Destroy() end
				self.handles[id] = nil
			end
			return
		end
		local part
		if e.at then
			-- a light at a fixed point of the set (a candle beside a
			-- photograph in an insert shot; before this a light could only ride an actor's part)
			part = Instance.new("Part")
			part.Name = "CutsceneLight"; part.Anchored = true; part.CanCollide = false; part.CanQuery = false
			part.CanTouch = false; part.Transparency = 1; part.Size = Vector3.new(0.2, 0.2, 0.2)
			part.Position = self:_target(e.at); part.Parent = self.live
		else
			part = self:_part(e.a, e.p or "Root")
		end
		if not part then return end
		local l = Instance.new("PointLight")
		l.Color = c3(e.color); l.Brightness = e.brightness or 4; l.Range = e.range or 12; l.Shadows = false
		l.Parent = part
		self.handles[id] = l
	elseif e.kind == "debris" then
		self:_debris(e)
	elseif e.kind == "afterimage" then
		local a = self.actors[e.a]
		if not a or a.hidden then return end
		local c = a.model:Clone()
		for _, d in ipairs(c:GetDescendants()) do
			if d:IsA("BasePart") then
				d.Anchored = true; d.CanCollide = false; d.CanQuery = false; d.CastShadow = false
				d.Material = Enum.Material.Neon; d.Color = c3(e.color or { 255, 230, 120 }); d.Transparency = 0.45
				if d:IsA("MeshPart") then d.TextureID = "" end
			elseif d:IsA("Decal") or d:IsA("Clothing") or d:IsA("Trail") or d:IsA("ParticleEmitter") or d:IsA("Humanoid") then
				d:Destroy()
			end
		end
		c.Parent = self.live
		local life = e.life or 0.35
		task.spawn(function()
			local t0 = os.clock()
			while os.clock() - t0 < life do
				local u = (os.clock() - t0) / life
				for _, d in ipairs(c:GetDescendants()) do
					if d:IsA("BasePart") then d.Transparency = 0.45 + 0.55 * u end
				end
				task.wait()
			end
			c:Destroy()
		end)
	elseif e.kind == "flare" then
		-- a camera-facing sparkle that blooms and dies at a point (a light-speed arrival: the
		-- four-point star anime draws where a character appears), plus a light burst on the set
		local part = Instance.new("Part")
		part.Anchored = true; part.CanCollide = false; part.CanQuery = false; part.Transparency = 1
		part.Size = Vector3.new(0.2, 0.2, 0.2)
		local on = e.a and self:_part(e.a, e.p or "Torso")
		part.CFrame = CFrame.new(on and on.Position or self:_target(e.at or { 0, 0, 0 }))
		part.Parent = self.live
		local bb = Instance.new("BillboardGui")
		bb.LightInfluence = 0; bb.Brightness = e.bright or 2.5; bb.AlwaysOnTop = false; bb.MaxDistance = 2000
		-- drawn toward the camera (camera-space offset): at a body's centre it was hidden INSIDE him
		bb.StudsOffset = Vector3.new(0, 0, e.toCam or 2.5)
		bb.Size = UDim2.new(0, 0, 0, 0); bb.Parent = part
		local img = Instance.new("ImageLabel")
		img.BackgroundTransparency = 1; img.Size = UDim2.fromScale(1, 1); img.Image = e.image
		img.ImageColor3 = c3(e.color or { 255, 255, 255 }); img.Parent = bb
		local l = Instance.new("PointLight")
		l.Color = c3(e.light or { 255, 214, 110 }); l.Range = e.range or 18; l.Shadows = false; l.Parent = part
		local life, size, spin = e.life or 0.45, e.size or 9, e.spin or 50
		task.spawn(function()
			local t0 = os.clock()
			while os.clock() - t0 < life do
				local u = (os.clock() - t0) / life
				-- snaps open in the first fifth, then shrinks away; a little spin sells the light
				local s = (u < 0.2) and (1 - (1 - u / 0.2) ^ 3) or (1 - (u - 0.2) / 0.8) ^ 1.6
				-- px: a fixed SCREEN size (an anime sparkle is drawn, not placed: in studs a close camera
				-- got a star bigger than the frame and saw only a wash of glow)
				if e.px then bb.Size = UDim2.fromOffset(e.px * s, e.px * s) else bb.Size = UDim2.new(size * s, 0, size * s, 0) end
				img.Rotation = spin * u
				img.ImageTransparency = u > 0.7 and (u - 0.7) / 0.3 or 0
				l.Brightness = (e.lightPeak or 9) * s
				task.wait()
			end
			part:Destroy()
		end)
	elseif e.kind == "hide" then
		local m = self:_findProp(e.asset, e.near)
		if m then
			for _, d in ipairs(m:GetDescendants()) do
				if d:IsA("BasePart") then d.LocalTransparencyModifier = 1 end
			end
			self.hiddenProps = self.hiddenProps or {}
			table.insert(self.hiddenProps, m)
		end
	elseif e.kind == "fracture" then
		self:_fracture(e)
	elseif e.kind == "physics" then
		self:_physicsProp(e)
	elseif e.kind == "ragdoll" then
		self:_ragdoll(e)
	elseif e.kind == "unragdoll" then
		self:_unragdoll(e)
	elseif e.kind == "gravity" then
		-- client-side only; Roblox's 196.2 makes a 40-stud building fall in under a second (toy-like)
		if not self.savedGravity then self.savedGravity = workspace.Gravity end
		workspace.Gravity = e.g
	elseif e.kind == "timescale" then
		for _, h in pairs(self.handles) do
			if type(h) == "table" and h.emitters then
				for _, em in ipairs(h.emitters) do em.TimeScale = e.scale end
			end
		end
	end
end

function P:_findProp(asset, near)
	local best, bd = nil, math.huge
	local at = self.origin + self.rot * Vector3.new(near[1], 0, near[2])
	for _, d in ipairs(workspace:GetDescendants()) do
		if (d:IsA("Model") or d:IsA("BasePart")) and d.Name:find(asset, 1, true) and not d:IsDescendantOf(self.live) then
			local p = d:IsA("Model") and d:GetPivot().Position or d.Position
			local dist = (Vector3.new(p.X, at.Y, p.Z) - at).Magnitude
			if dist < bd then best, bd = d, dist end
		end
	end
	return bd < 12 and best or nil
end

-- Take a placed map prop out of the world for the rest of the cutscene WITHOUT touching the
-- server copy: invisible and non-colliding locally (a hidden prop that still collides would
-- launch its own chunks), restored at cleanup.
function P:_breakProp(m)
	self.brokenProps = self.brokenProps or {}
	local rec = { m = m, parts = {} }
	local list = m:IsA("BasePart") and { m } or m:GetDescendants()
	for _, d in ipairs(list) do
		if d:IsA("BasePart") then
			table.insert(rec.parts, { p = d, cc = d.CanCollide, cq = d.CanQuery })
			d.LocalTransparencyModifier = 1; d.CanCollide = false; d.CanQuery = false
		end
	end
	table.insert(self.brokenProps, rec)
end

local function propMesh(m)
	if m:IsA("BasePart") then return m end
	for _, d in ipairs(m:GetDescendants()) do
		if d:IsA("BasePart") then return d end
	end
end

-- Physical destruction: swap a prop for its pre-fractured chunks (ReplicatedStorage.CutsceneFractures,
-- made by fracture.py) and let Roblox physics bring it down. Chunks near the impact are blown away
-- from it (falling off with distance); the rest only fall where nothing holds them up, so a hole
-- punched low makes the floors above slump into it. Client-created, so the client simulates them.
--   e.at      impact point (target spec)       e.power  launch speed at the impact (studs/s)
--   e.radius  falloff radius of the blast      e.dir    optional push direction (blended in)
--   e.topple  {x, y, z} velocity per unit height (tips the upper floors over)
--   e.loosen  0..1 random shove to every chunk so a building crumbles instead of standing
--   e.slump   studs/s down (and along dir) for every chunk above the impact: the floors over a
--             punched hole lose their support. Without it Voronoi chunks stack stably and a hit
--             reads as a hole, not a collapse (shop test: 9/24 chunks moved; with slump 16: 23/24)
function P:_fracture(e)
	local m = self:_findProp(e.asset, e.near)
	local tpl = game:GetService("ReplicatedStorage"):FindFirstChild("CutsceneFractures")
	tpl = tpl and tpl:FindFirstChild(e.asset)
	if not m or not tpl then warn("[Cutscene] fracture: missing prop or template " .. e.asset); return end
	local mesh = propMesh(m)
	local c = tpl:Clone()
	c:PivotTo(mesh.CFrame)
	self:_breakProp(m)
	local at = self:_target(e.at)
	local power, radius = e.power or 60, e.radius or 12
	local dir = e.dir and v3(e.dir).Unit
	local topple = e.topple and v3(e.topple)
	local base = mesh.Position.Y - mesh.Size.Y / 2
	local h = math.max(mesh.Size.Y, 1)
	local rng = Random.new(e.seed or 11)
	c.Parent = self.live
	for _, p in ipairs(c:GetDescendants()) do
		if p:IsA("BasePart") then
			p.Anchored = false; p.CanCollide = true; p.CanQuery = false; p.CanTouch = false
			p.CustomPhysicalProperties = PhysicalProperties.new(e.density or 2.4, 0.6, 0.15)
			local d = p.Position - at
			local fall = math.clamp(1 - d.Magnitude / radius, 0, 1)
			local away = d.Magnitude > 0.01 and d.Unit or Vector3.new(0, 1, 0)
			local push = dir and (away * 0.45 + dir * 0.55).Unit or away
			local v = push * power * fall ^ 1.4
			v += Vector3.new(rng:NextNumber(-1, 1), rng:NextNumber(0, 0.8), rng:NextNumber(-1, 1)) * power * 0.25 * fall
			if topple then v += topple * ((p.Position.Y - base) / h) end
			if e.loosen then v += Vector3.new(rng:NextNumber(-1, 1), rng:NextNumber(-0.3, 0.3), rng:NextNumber(-1, 1)) * e.loosen * 14 end
			if e.slump and p.Position.Y > at.Y - 2 then
				v += Vector3.new(0, -e.slump, 0) + (dir or away) * e.slump * 0.5
			end
			p.AssemblyLinearVelocity = v
			p.AssemblyAngularVelocity = Vector3.new(rng:NextNumber(-1, 1), rng:NextNumber(-1, 1), rng:NextNumber(-1, 1)) * (3 + 10 * fall)
		end
	end
end

-- A whole prop (car, bus, billboard, lamp) becomes a physics body: a local clone takes the prop's
-- place and is launched with e.vel (+ e.ang spin), or by an impulse e.push applied at e.at so it
-- rolls the way a real hit would turn it.
function P:_physicsProp(e)
	local m = self:_findProp(e.asset, e.near)
	if not m then warn("[Cutscene] physics: missing prop " .. e.asset); return end
	local c = m:Clone()
	self:_breakProp(m)
	-- kit props sit a hair INTO the terrain; released there, contact resolution pins them (the
	-- billboard only tipped 16 deg under a full push). Lift them clear before letting go.
	c:PivotTo(c:GetPivot() + Vector3.new(0, e.lift or 0.35, 0))
	c.Parent = self.live
	local parts = {}
	for _, p in ipairs(c:IsA("BasePart") and { c } or c:GetDescendants()) do
		if p:IsA("BasePart") then
			p.Anchored = false; p.CanCollide = true; p.CanQuery = false; p.CanTouch = false
			p.LocalTransparencyModifier = 0
			if e.density then p.CustomPhysicalProperties = PhysicalProperties.new(e.density, 0.5, 0.2) end
			table.insert(parts, p)
		end
	end
	for i = 2, #parts do
		local w = Instance.new("WeldConstraint"); w.Part0 = parts[1]; w.Part1 = parts[i]; w.Parent = parts[1]
	end
	local root = parts[1]
	if e.vel then root.AssemblyLinearVelocity = v3(e.vel) end
	if e.ang then root.AssemblyAngularVelocity = v3(e.ang) end
	if e.push then
		root:ApplyImpulseAtPosition(v3(e.push) * root.AssemblyMass, e.at and self:_target(e.at) or root.Position)
	end
end

-- RAGDOLL: from this moment the actor is a physics body. Every limb joint becomes a limited
-- BallSocketConstraint, the limbs collide, the Humanoid stops fighting, and the body keeps the
-- velocity it was thrown with, so it crumples against whatever it hit (a bus, a wall, rubble)
-- and ends on the floor instead of standing upright where its last key left it.
-- Keyframes for the actor are ignored from here; faces still change. Client-created: the client
-- simulates it. e.vel = launch velocity (studs/s), e.spin = angular velocity (rad/s).
local RAG_LIMITS = { Neck = { 35, 30 }, RS = { 95, 45 }, LS = { 95, 45 }, RH = { 70, 30 }, LH = { 70, 30 } }
function P:_ragdoll(e)
	local a = self.actors[e.a]
	if not a or a.ragdoll then return end
	a.ragdoll = true
	local m = a.model
	a.ragSaved = { parts = {}, joints = {} }
	local hum = m:FindFirstChildOfClass("Humanoid")
	if hum then
		pcall(function()
			hum.RequiresNeck = false
			hum.BreakJointsOnDeath = false
			hum.EvaluateStateMachine = false
			hum.PlatformStand = true
		end)
	end
	for key, lim in pairs(RAG_LIMITS) do
		local mo = a.motors[key]
		if mo and mo.Part0 and mo.Part1 then
			local a0 = Instance.new("Attachment"); a0.CFrame = mo.C0; a0.Parent = mo.Part0
			local a1 = Instance.new("Attachment"); a1.CFrame = mo.C1; a1.Parent = mo.Part1
			local bs = Instance.new("BallSocketConstraint")
			bs.Attachment0, bs.Attachment1 = a0, a1
			bs.LimitsEnabled = true; bs.UpperAngle = lim[1]
			bs.TwistLimitsEnabled = true; bs.TwistLowerAngle = -lim[2]; bs.TwistUpperAngle = lim[2]
			bs.Parent = mo.Part0
			mo.Enabled = false
			table.insert(a.ragSaved.joints, { mo = mo, made = { a0, a1, bs } })
		end
	end
	local body = { Torso = true, ["Left Arm"] = true, ["Right Arm"] = true, ["Left Leg"] = true, ["Right Leg"] = true,
		Head = true, hhead = true }
	local root = m:FindFirstChild("HumanoidRootPart")
	for _, d in ipairs(m:GetDescendants()) do
		if d:IsA("BasePart") then
			table.insert(a.ragSaved.parts, { p = d, anch = d.Anchored, cc = d.CanCollide, ml = d.Massless })
			d.Anchored = false
			if body[d.Name] then
				d.CanCollide = true
				d.CustomPhysicalProperties = PhysicalProperties.new(0.9, 0.9, 0, 1, 1)   -- grippy, no bounce: a body lands and stays
			else
				d.CanCollide = false; d.Massless = true   -- hair, hats, swords ride along
			end
		end
	end
	if root then root.CanCollide = false; root.Massless = true end
	local torso = m:FindFirstChild("Torso")
	if torso then
		local v = e.vel and v3(e.vel) or Vector3.zero
		local w = e.spin and v3(e.spin) or Vector3.new(math.random() * 6 - 3, math.random() * 6 - 3, math.random() * 6 - 3)
		for _, d in ipairs(m:GetDescendants()) do
			if d:IsA("BasePart") then d.AssemblyLinearVelocity = v; d.AssemblyAngularVelocity = w end
		end
	end
end

-- UNRAGDOLL: hand a ragdolled actor back to its keyframes (on a cut, so the snap from wherever
-- physics left it to the keyed pose is never seen): joints back to Motor6Ds, root anchored,
-- collisions as they were. A character knocked down who has to get up again uses this.
function P:_unragdoll(e)
	local a = self.actors[e.a]
	if not a or not a.ragdoll then return end
	for _, j in ipairs(a.ragSaved.joints) do
		for _, inst in ipairs(j.made) do inst:Destroy() end
		j.mo.Enabled = true
	end
	for _, r in ipairs(a.ragSaved.parts) do
		r.p.AssemblyLinearVelocity = Vector3.zero; r.p.AssemblyAngularVelocity = Vector3.zero
		r.p.CanCollide = r.cc; r.p.Massless = r.ml
	end
	for _, r in ipairs(a.ragSaved.parts) do r.p.Anchored = r.anch end
	local hum = a.model:FindFirstChildOfClass("Humanoid")
	if hum then pcall(function() hum.PlatformStand = false end) end
	a.ragdoll, a.ragSaved = false, nil
end

function P:_debris(e)
	local at = self:_target(e.at)
	local rng = Random.new(e.seed or 7)
	for _ = 1, e.count or 12 do
		local p = Instance.new("Part")
		local s = rng:NextNumber(e.size and e.size[1] or 0.3, e.size and e.size[2] or 1.1)
		p.Size = Vector3.new(s, s * rng:NextNumber(0.6, 1), s)
		p.Color = c3(e.color or { 120, 124, 138 })
		p.Material = Enum.Material.Slate
		p.CanCollide = true; p.CanQuery = false; p.CanTouch = false; p.CastShadow = false
		p.CFrame = CFrame.new(at + Vector3.new(rng:NextNumber(-1, 1), rng:NextNumber(0, 1.5), rng:NextNumber(-1, 1)))
			* CFrame.Angles(rng:NextNumber(0, 6.28), rng:NextNumber(0, 6.28), 0)
		local dir = e.dir and v3(e.dir).Unit or Vector3.new(0, 1, 0)
		local spread = Vector3.new(rng:NextNumber(-1, 1), rng:NextNumber(0.2, 1.2), rng:NextNumber(-1, 1))
		p.AssemblyLinearVelocity = (dir + spread * (e.spread or 0.8)).Unit * rng:NextNumber(0.6, 1) * (e.speed or 40)
		p.AssemblyAngularVelocity = Vector3.new(rng:NextNumber(-20, 20), rng:NextNumber(-20, 20), rng:NextNumber(-20, 20))
		p.Parent = self.live
		task.delay(e.life or 4, function()
			for i = 1, 10 do p.Transparency = i / 10; task.wait(0.05) end
			p:Destroy()
		end)
	end
end

---------------------------------------------------------------------------- play

function P:play(onDone)
	-- an edit-mode preview cast left in the place (no _G.CSX() before Play) is copied into the session
	-- as frozen duplicates standing in shots (a ghost actor once blocked a whole shot)
	local ghost = workspace:FindFirstChild("CutscenePreview")
	if ghost then ghost:Destroy() end
	if not self.actors then self:setup() end
	local lp = Players.LocalPlayer
	local cam = self.camera
	local savedType = cam.CameraType
	cam.CameraType = Enum.CameraType.Scriptable
	pcall(function() StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.All, false) end)
	-- the Roblox menu/topbar pill is not CoreGui: hide it too, or it sits in every shot
	pcall(function() StarterGui:SetCore("TopbarEnabled", false) end)
	-- never WaitForChild without a timeout here: a place without the default PlayerModule
	-- would yield forever inside this pcall and the cutscene would never bind its loop
	local controls
	pcall(function()
		local ps = lp:FindFirstChild("PlayerScripts")
		-- FindFirstChild, never a wait: a place with no default PlayerModule
		-- paid a full second of frozen first-person view before every cutscene, which
		-- also put a 3.2 s per-player scene a second behind the server's hold
		local pm = ps and ps:FindFirstChild("PlayerModule")
		if pm then
			controls = require(pm):GetControls()
			controls:Disable()
		end
	end)
	-- STREAMING: with StreamingEnabled only the area around the player's character is loaded. A set
	-- built 1600 studs from the spawn played as bare ground (first take) while every
	-- edit-mode preview looked right. Park the (hidden) character at the stage so the streaming
	-- focus follows it, ask for the area, and wait for it before the first frame.
	local parked
	pcall(function()
		local hrp = lp.Character and lp.Character:FindFirstChild("HumanoidRootPart")
		if hrp then
			parked = { hrp = hrp, cf = hrp.CFrame, anchored = hrp.Anchored }
			hrp.Anchored = true
			-- high above the stage, not on it: an invisible character at the origin still
			-- collides with debris and physics props
			hrp.CFrame = CFrame.new(self.origin + Vector3.new(0, 160, 0))
		end
		if workspace.StreamingEnabled then
			lp:RequestStreamAroundAsync(self.origin, 15)
		end
	end)
	-- a black cover while things load and kits warm: the 3D view keeps rendering behind an opaque
	-- ScreenGui, and t = 0 opens from black anyway
	local cover = Instance.new("ScreenGui")
	cover.Name = "CutsceneCover"; cover.IgnoreGuiInset = true; cover.DisplayOrder = 10000; cover.ResetOnSpawn = false
	local coverFrame = Instance.new("Frame")
	coverFrame.Size = UDim2.fromScale(1, 1); coverFrame.BackgroundColor3 = Color3.new(0, 0, 0); coverFrame.BorderSizePixel = 0
	coverFrame.Parent = cover
	pcall(function() cover.Parent = lp:WaitForChild("PlayerGui", 2) end)
	self.cover = cover
	-- wait (max 6 s; 20 s with kits: a drawn flipbook kit carries hundreds of frame textures) for every
	-- face and overlay image to download before t = 0
	local plist = {}
	for _, d in ipairs(self.faceDecals or {}) do table.insert(plist, d) end
	for _, id in ipairs(self.data.images or {}) do local d = Instance.new("Decal"); d.Texture = id; table.insert(plist, d) end
	local loaded = false
	task.spawn(function()
		-- kit templates first: a mesh or SurfaceAppearance map first fetched mid-move draws blank or
		-- as a solid tinted square (roblox-vfx: preload every template, by id)
		for _, rec in pairs(self.kits or {}) do pcall(rec.kit.preload, rec.template) end
		pcall(ContentProvider.PreloadAsync, ContentProvider, plist)
		loaded = true
	end)
	local w0 = os.clock()
	-- opts.maxPreload (setup): a cutscene driven by a server-held game state cannot wait 6 s for
	-- images that are still processing after an upload (a scene once ran
	-- 6 s behind the server's hold on a first play)
	local hasKits = next(self.kits or {}) ~= nil
	local cap = self.maxPreload or 6
	if hasKits then cap = math.max(cap, 20) end
	while not loaded and os.clock() - w0 < cap do task.wait() end
	if not loaded then warn(string.format("[Cutscene] still loading after %d s: starting anyway (first uses may draw blank)", cap)) end
	-- quick warm (roblox-vfx references/warm_kit.luau): draw every kit mesh and emitter texture once
	-- for a few frames under the cover, or fresh MeshPart + SurfaceAppearance pairs draw pale and
	-- particle textures hitch the first time the move plays
	for _, rec in pairs(self.kits or {}) do
		pcall(warmKit, rec.template, CFrame.new(self.origin + Vector3.new(0, 400, 0)), cam)
	end
	local events = self.data.events
	local nextEvent = 1
	local start = os.clock()
	local done = false
	local function finish()
		if done then return end
		done = true
		RunService:UnbindFromRenderStep("Cutscene")
		self:cleanup()
		cam.CameraType = savedType
		cam.FieldOfView = 70
		if parked then
			pcall(function()
				parked.hrp.CFrame = parked.cf
				parked.hrp.Anchored = parked.anchored
			end)
		end
		pcall(function() StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.All, true) end)
		pcall(function() StarterGui:SetCore("TopbarEnabled", true) end)
		if controls then controls:Enable() end
		if onDone then onDone() end
	end
	RunService:BindToRenderStep("Cutscene", Enum.RenderPriority.Camera.Value + 1, function()
		if self.cover then self.cover:Destroy(); self.cover = nil end
		local t = os.clock() - start
		if self.skipRequested or t >= self.duration then finish(); return end
		while nextEvent <= #events and events[nextEvent].t <= t do
			local ok, err = pcall(self._fire, self, events[nextEvent])
			if not ok then warn("[Cutscene] event " .. tostring(events[nextEvent].kind) .. ": " .. tostring(err)) end
			nextEvent += 1
		end
		self:evaluate(t)
		-- the parked character FOLLOWS the camera (120 studs above it). Roblox only simulates a
		-- client's physics near that client's character: parked at the stage origin, a space
		-- scene's ragdolls (1350 studs up) had their velocity set and never moved. Following the
		-- camera also keeps streaming centred on whatever is being filmed.
		if parked and t - (self.lastPark or -1) > 0.2 then
			self.lastPark = t
			pcall(function() parked.hrp.CFrame = CFrame.new(cam.CFrame.Position + Vector3.new(0, 120, 0)) end)
		end
		-- keep the player's own character out of every shot
		local ch = lp.Character
		if ch then
			for _, d in ipairs(ch:GetDescendants()) do
				if d:IsA("BasePart") or d:IsA("Decal") then d.LocalTransparencyModifier = 1 end
			end
		end
	end)
	return finish
end

function P:cleanup()
	-- kit blooms and world dims first: _restoreEnv then puts back what an env preset changed
	for _, rec in ipairs(self.kitBlooms or {}) do
		if rec.bloom then rec.bloom:Destroy(); rec.bloom = nil end
		for _, d in ipairs(rec.off) do if d.Parent then d.Enabled = true end end
	end
	self.kitBlooms = {}
	if self.exposure0 then game:GetService("Lighting").ExposureCompensation = self.exposure0; self.exposure0 = nil end
	self:_restoreEnv()
	for _, mm in ipairs(self.mapMoves or {}) do
		pcall(function()
			if mm.inst:IsA("Model") then mm.inst:PivotTo(mm.orig) else mm.inst.CFrame = mm.orig end
		end)
	end
	self.mapMoves = nil
	for _, h in pairs(self.handles or {}) do
		pcall(function() if typeof(h) == "Instance" then h:Destroy() else h.destroy() end end)
	end
	self.handles = {}
	for _, c in ipairs(self.kitConns or {}) do c:Disconnect() end
	for _, h in ipairs(self.kitHandles or {}) do
		pcall(function()
			if h.folder then h.folder:Destroy() end
			for _, d in ipairs(h.lighting or {}) do d:Destroy() end
			if h.actorFolder then h.actorFolder:Destroy() end
		end)
	end
	self.kitHandles, self.kitConns = {}, {}
	if self.cover then self.cover:Destroy(); self.cover = nil end
	for _, m in ipairs(self.hiddenProps or {}) do
		for _, d in ipairs(m:GetDescendants()) do
			if d:IsA("BasePart") then d.LocalTransparencyModifier = 0 end
		end
	end
	self.hiddenProps = nil
	for _, rec in ipairs(self.brokenProps or {}) do
		for _, r in ipairs(rec.parts) do
			pcall(function()
				r.p.LocalTransparencyModifier = 0; r.p.CanCollide = r.cc; r.p.CanQuery = r.cq
			end)
		end
	end
	self.brokenProps = nil
	if self.savedGravity then workspace.Gravity = self.savedGravity; self.savedGravity = nil end
	if self.live then self.live:Destroy() end
	if self.gui then self.gui:Destroy() end
	if self.cc then self.cc:Destroy() end
	if self.dof then self.dof:Destroy() end
	if self.soundFolder then self.soundFolder:Destroy() end
	local lp = Players.LocalPlayer
	if lp and lp.Character then
		for _, d in ipairs(lp.Character:GetDescendants()) do
			if d:IsA("BasePart") or d:IsA("Decal") then d.LocalTransparencyModifier = 0 end
		end
	end
	self.actors = nil
end

return P
