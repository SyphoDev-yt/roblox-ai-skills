--!strict
-- GameCamera - the ONE gameplay camera driver. Modes: Follow (Roblox's own camera), Shoulder
-- (over-the-shoulder, Scriptable) and LockOn (Scriptable, swings to a target). On top of any
-- mode it layers offsets - recoil here, shake and FOV punch from Juice - and REMOVES last frame's
-- offset before the stock camera runs, so nothing ever accumulates into the aim (no drift).
-- Nothing else writes Camera.CFrame or FieldOfView during gameplay; a cutscene or VFX set-piece
-- takes the camera with Suspend() or the LocalPlayer attribute "CameraOwner" (camera.md).
-- COPY TO src/client/Controllers/GameCamera.luau (drop ".client": Knit loads ModuleScripts only).
-- Ideas ported from TabooHarmony/roblox-brain (MIT), roblox-camera, and
-- gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), camera-systems (no code copied).

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Knit = require(ReplicatedStorage.Packages.Knit)
local FeelConfig = require(ReplicatedStorage.Shared.Config.FeelConfig)
local JuiceMath = require(ReplicatedStorage.Shared.Core.JuiceMath)

local CFG = FeelConfig.Camera
-- Two halves of one driver, around the stock camera (Camera priority 200): undo our offset just
-- before it reads Camera.CFrame, apply the frame's offset just after it writes. A rotational kick
-- re-based on the camera's own CFrame drifted 1.7-17.8 degrees in roblox-brain's field tests.
local STRIP = "GameCamera.Strip"
local APPLY = "GameCamera.Apply"

export type Mode = "Follow" | "Shoulder" | "LockOn"
-- A layer returns (pitch, yaw, roll) in degrees and an FOV delta, for this frame only.
export type Layer = (dt: number) -> (number, number, number, number)

local GameCamera = Knit.CreateController({
	Name = "GameCamera",
	Mode = "Follow" :: Mode,
	_returnMode = "Follow" :: Mode,
	_layers = {} :: { [string]: Layer },
	_offset = CFrame.identity,
	_fovDelta = 0,
	_writtenCFrame = nil :: CFrame?,
	_writtenFov = nil :: number?,
	_yaw = 0,
	_pitch = 0,
	_distance = CFG.Shoulder.Back,
	_recoilPitch = 0,
	_recoilYaw = 0,
	_target = nil :: Model?,
	_lostSight = 0,
	_suspended = {} :: { [string]: boolean },
	_typeRelease = nil :: (() -> ())?,
	_attrRelease = nil :: (() -> ())?,
	_cursorFree = false,
	_input = nil :: any,
})

local function shortestDelta(from: number, to: number): number
	return (to - from + 180) % 360 - 180
end

local function character(): (Model?, BasePart?, Humanoid?)
	local char = Players.LocalPlayer.Character
	if not char then
		return nil, nil, nil
	end
	local root = char:FindFirstChild("HumanoidRootPart")
	local humanoid = char:FindFirstChildOfClass("Humanoid")
	if not root or not root:IsA("BasePart") or not humanoid then
		return char, nil, nil
	end
	return char, root, humanoid
end

function GameCamera:_expectedType(): Enum.CameraType
	return if self.Mode == "Follow" then Enum.CameraType.Custom else Enum.CameraType.Scriptable
end

-- Offsets ----------------------------------------------------------------------------------------

--- Register (or with nil, remove) an offset layer. Juice registers "Juice" for shake + FOV punch.
function GameCamera:SetLayer(name: string, layer: Layer?)
	self._layers[name] = layer
end

--- Kick the view by (pitch, yaw) degrees. It springs back to EXACTLY where it was: recoil is a
--- layer, never added to the aim. A gun that should climb and stay must change the aim on purpose.
function GameCamera:Recoil(pitchDegrees: number, yawDegrees: number)
	self._recoilPitch += pitchDegrees
	self._recoilYaw += yawDegrees
end

function GameCamera:_strip()
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	-- Undo only what we wrote, and only if nobody wrote since. Compared with the value the camera
	-- RETURNED after our write: CFrame and FOV are stored at float precision.
	if self._writtenCFrame and cam.CFrame == self._writtenCFrame then
		cam.CFrame = cam.CFrame * self._offset:Inverse()
	end
	if self._writtenFov and cam.FieldOfView == self._writtenFov then
		cam.FieldOfView -= self._fovDelta
	end
	self._writtenCFrame, self._writtenFov = nil, nil
	self._offset, self._fovDelta = CFrame.identity, 0
end

function GameCamera:_applyLayers(cam: Camera, dt: number)
	local rc = CFG.Recoil
	self._recoilPitch = JuiceMath.recoilStep(self._recoilPitch, dt, rc.ReturnRate, rc.Epsilon)
	self._recoilYaw = JuiceMath.recoilStep(self._recoilYaw, dt, rc.ReturnRate, rc.Epsilon)
	local p, y, r, f = self._recoilPitch, self._recoilYaw, 0, 0
	for name, layer in self._layers do
		local ok, lp, ly, lr, lf = pcall(layer, dt)
		if ok then
			p += lp
			y += ly
			r += lr
			f += lf
		else
			-- Cosmetics never break the camera (standing rule 4): drop the layer, say why.
			warn(`[GameCamera] layer {name} removed: {lp}`)
			self._layers[name] = nil
		end
	end
	if p ~= 0 or y ~= 0 or r ~= 0 then
		local offset = CFrame.Angles(0, math.rad(y), 0) * CFrame.Angles(math.rad(p), 0, math.rad(r))
		cam.CFrame = cam.CFrame * offset
		self._offset = offset
		self._writtenCFrame = cam.CFrame
	end
	if f ~= 0 then
		local before = cam.FieldOfView
		cam.FieldOfView = math.clamp(before + f, 1, 120)
		self._writtenFov = cam.FieldOfView
		self._fovDelta = cam.FieldOfView - before
	end
end

-- Scripted modes ---------------------------------------------------------------------------------

function GameCamera:_lockPart(root: BasePart, cam: Camera, dt: number): BasePart?
	local target = self._target
	if not target or not target.Parent then
		return nil
	end
	local humanoid = target:FindFirstChildOfClass("Humanoid")
	if humanoid and humanoid.Health <= 0 then
		return nil
	end
	local part = target.PrimaryPart or target:FindFirstChild("HumanoidRootPart")
	if not part or not part:IsA("BasePart") then
		return nil
	end
	local lock = CFG.LockOn
	if (part.Position - root.Position).Magnitude > lock.BreakDistance then
		return nil
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { root.Parent :: Instance, target }
	local blocked =
		Workspace:Raycast(cam.CFrame.Position, part.Position - cam.CFrame.Position, params)
	self._lostSight = if blocked then self._lostSight + dt else 0
	if self._lostSight > lock.LoseSightSeconds then
		return nil
	end
	return part
end

function GameCamera:_scriptedBase(
	cam: Camera,
	dt: number,
	lookYaw: number,
	lookPitch: number
): boolean
	local char, root, humanoid = character()
	if not char or not root or not humanoid then
		return false
	end
	if cam.CameraType ~= Enum.CameraType.Scriptable then
		cam.CameraType = Enum.CameraType.Scriptable
	end
	if self.Mode == "LockOn" then
		local part = self:_lockPart(root, cam, dt)
		if not part then
			self:_endLock()
			return false
		end
		local to = part.Position - root.Position
		local wantYaw = math.deg(math.atan2(-to.X, -to.Z))
		local a = JuiceMath.expAlpha(CFG.LockOn.TurnRate, dt)
		self._yaw += shortestDelta(self._yaw, wantYaw) * a
		self._pitch += (CFG.LockOn.Pitch - self._pitch) * a
	else
		self._yaw += lookYaw
		self._pitch = math.clamp(self._pitch + lookPitch, CFG.PitchMin, CFG.PitchMax)
	end

	local sh = CFG.Shoulder
	local pivot = root.Position + Vector3.new(0, sh.PivotHeight, 0)
	local rot = CFrame.fromEulerAnglesYXZ(math.rad(self._pitch), math.rad(self._yaw), 0)
	local arm = rot:VectorToWorldSpace(Vector3.new(sh.Right, sh.Up, sh.Back))
	-- Occlusion: pull in at once when something is between, ease back out (no pop, no wall-peek).
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { char }
	local hit = Workspace:Spherecast(pivot, sh.ProbeRadius, arm, params)
	local want = if hit then math.max(0.5, hit.Distance) else arm.Magnitude
	if want < self._distance then
		self._distance = want
	else
		self._distance += (want - self._distance) * JuiceMath.expAlpha(CFG.ZoomReturnRate, dt)
	end
	cam.CFrame = CFrame.new(pivot + arm.Unit * self._distance) * rot
	cam.Focus = CFrame.new(pivot) -- Scriptable: nobody else updates Focus (lighting detail)

	-- The character faces where the camera looks, shift-lock style.
	humanoid.AutoRotate = false
	root.CFrame = CFrame.new(root.Position) * CFrame.Angles(0, math.rad(self._yaw), 0)
	if not self._cursorFree and self._input and self._input.Device == "KeyboardAndMouse" then
		UserInputService.MouseBehavior = Enum.MouseBehavior.LockCenter
	end
	return true
end

function GameCamera:_frame(dt: number)
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	-- Always drain look input, even while suspended, so a cutscene does not bank a big turn.
	local lookYaw, lookPitch = 0, 0
	if self._input then
		lookYaw, lookPitch = self._input:ConsumeLook(dt)
	end
	if next(self._suspended) ~= nil then
		return
	end
	if self.Mode ~= "Follow" and not self:_scriptedBase(cam, dt, lookYaw, lookPitch) then
		return
	end
	self:_applyLayers(cam, dt)
end

-- Modes ------------------------------------------------------------------------------------------

function GameCamera:_restoreFollow()
	local cam = Workspace.CurrentCamera
	local _, _, humanoid = character()
	if cam then
		cam.CameraType = Enum.CameraType.Custom
		if humanoid then
			cam.CameraSubject = humanoid -- the CURRENT character, never a snapshot from before
		end
	end
	if humanoid then
		humanoid.AutoRotate = true
	end
	UserInputService.MouseBehavior = Enum.MouseBehavior.Default
end

function GameCamera:SetMode(mode: Mode)
	if mode == self.Mode then
		return
	end
	self:_strip()
	local cam = Workspace.CurrentCamera
	if self.Mode == "Follow" and cam then
		-- Start the scripted mode looking where the stock camera looked: no snap.
		local look = cam.CFrame.LookVector
		self._yaw = math.deg(math.atan2(-look.X, -look.Z))
		self._pitch = math.clamp(math.deg(math.asin(look.Y)), CFG.PitchMin, CFG.PitchMax)
		self._distance = CFG.Shoulder.Back
	end
	if mode ~= "LockOn" then
		self._target = nil
	end
	self.Mode = mode
	if mode == "Follow" then
		self:_restoreFollow()
	end
end

function GameCamera:_endLock()
	self._target = nil
	self._lostSight = 0
	self:SetMode(self._returnMode)
end

function GameCamera:ToggleLockOn()
	if self.Mode == "LockOn" then
		self:_endLock()
		return
	end
	local cam = Workspace.CurrentCamera
	local char, root = character()
	if not cam or not char or not root then
		return
	end
	local lock = CFG.LockOn
	local models: { Model } = {}
	for _, tagged in CollectionService:GetTagged(lock.Tag) do
		if tagged:IsA("Model") then
			table.insert(models, tagged)
		end
	end
	for _, player in Players:GetPlayers() do
		if player ~= Players.LocalPlayer and player.Character then
			table.insert(models, player.Character)
		end
	end
	local candidates: { JuiceMath.LockCandidate } = {}
	local kept: { Model } = {}
	for _, model in models do
		local part = model.PrimaryPart or model:FindFirstChild("HumanoidRootPart")
		if model ~= char and part and part:IsA("BasePart") then
			local to = part.Position - cam.CFrame.Position
			local cos = math.clamp(cam.CFrame.LookVector:Dot(to.Unit), -1, 1)
			table.insert(candidates, {
				angle = math.deg(math.acos(cos)),
				distance = (part.Position - root.Position).Magnitude,
			})
			table.insert(kept, model)
		end
	end
	local pick = JuiceMath.pickLockTarget(candidates, lock.MaxAngle, lock.MaxDistance)
	if pick then
		self._target = kept[pick]
		self._returnMode = self.Mode
		self:SetMode("LockOn")
	end
end

--- Menus call SetCursorFree(true) so the mouse is not held at the centre under a shop window.
function GameCamera:SetCursorFree(free: boolean)
	self._cursorFree = free
	if free then
		UserInputService.MouseBehavior = Enum.MouseBehavior.Default
	end
end

-- Hand-off ---------------------------------------------------------------------------------------

--- A cutscene, a VFX set-piece or a spectate camera takes the camera: GameCamera stops writing
--- and removes its offsets now. Call the returned function to give it back (idempotent); it resumes
--- when the LAST owner has released.
function GameCamera:Suspend(owner: string): () -> ()
	self:_strip()
	self._suspended[owner] = true
	UserInputService.MouseBehavior = Enum.MouseBehavior.Default
	local released = false
	return function()
		if released then
			return
		end
		released = true
		self._suspended[owner] = nil
		if next(self._suspended) == nil then
			self:_resume()
		end
	end
end

function GameCamera:_resume()
	local cam = Workspace.CurrentCamera
	if cam then
		cam.FieldOfView = CFG.BaseFov -- a cutscene's FOV is not inherited
	end
	self._recoilPitch, self._recoilYaw = 0, 0
	self._distance = CFG.Shoulder.Back
	if self.Mode == "Follow" then
		self:_restoreFollow()
	end
end

function GameCamera:_watchCamera(cam: Camera)
	-- Follow mode cannot see a foreign writer except by CameraType changing under it. Compare with
	-- what the mode expects (not with a "we are setting it" flag: deferred signals arrive late).
	cam:GetPropertyChangedSignal("CameraType"):Connect(function()
		-- Only in Follow: a scripted mode sets Scriptable itself, and suspending it here when a
		-- cutscene hands back Custom would wait forever for a Scriptable that only we would set.
		local foreign = cam.CameraType ~= self:_expectedType()
		if foreign and self.Mode == "Follow" and not self._typeRelease then
			self._typeRelease = self:Suspend("CameraType")
		elseif not foreign and self._typeRelease then
			local release = self._typeRelease
			self._typeRelease = nil
			release()
		end
	end)
end

-- Lifecycle --------------------------------------------------------------------------------------

function GameCamera:KnitStart()
	local okInput, input = pcall(function()
		return Knit.GetController("InputActions")
	end)
	if okInput then
		self._input = input
		input.Pressed:Connect(function(action: string)
			if action == "LockOn" then
				self:ToggleLockOn()
			elseif action == "Shoulder" then
				self:SetMode(if self.Mode == "Follow" then "Shoulder" else "Follow")
			end
		end)
	else
		warn("[GameCamera] no InputActions controller: scripted modes get no look input")
	end

	local player = Players.LocalPlayer
	player:GetAttributeChangedSignal("CameraOwner"):Connect(function()
		local owner = player:GetAttribute("CameraOwner")
		local taken = typeof(owner) == "string" and owner ~= ""
		if taken and not self._attrRelease then
			self._attrRelease = self:Suspend(`attribute:{owner}`)
		elseif not taken and self._attrRelease then
			local release = self._attrRelease
			self._attrRelease = nil
			release()
		end
	end)
	player.CharacterAdded:Connect(function()
		self._target = nil
		if self.Mode == "LockOn" then
			self:_endLock()
		end
		self._distance = CFG.Shoulder.Back
	end)

	if Workspace.CurrentCamera then
		self:_watchCamera(Workspace.CurrentCamera)
	end
	Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(function()
		if Workspace.CurrentCamera then
			self:_watchCamera(Workspace.CurrentCamera)
		end
	end)

	local cameraPriority = Enum.RenderPriority.Camera.Value
	RunService:BindToRenderStep(STRIP, cameraPriority - 1, function()
		self:_strip()
	end)
	RunService:BindToRenderStep(APPLY, cameraPriority + 1, function(dt: number)
		self:_frame(dt)
	end)
end

return GameCamera
