--!strict
-- Juice - gameplay game feel on the client: hit-stop that survives overlapping hits, decaying
-- trauma shake, FOV punch, a rate-limited flash, and the knockback the server asks this client
-- to apply to its own character. Every effect is scaled by the player's settings (LocalPlayer
-- attributes SettingShake 0..1, SettingReducedFlash, SettingReduceMotion), and shake/flash OFF are honoured.
-- Shake and FOV go through GameCamera as a layer: Juice never writes the camera itself.
-- COPY TO src/client/Controllers/Juice.luau (drop ".client": Knit loads ModuleScripts only).
-- Needs "Impulse" declared in Net.luau (server -> ONE client: apply this knockback).
-- Ideas ported from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), game-feel.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Knit = require(ReplicatedStorage.Packages.Knit)
local Net = require(ReplicatedStorage.Shared.Net)
local FeelConfig = require(ReplicatedStorage.Shared.Config.FeelConfig)
local JuiceMath = require(ReplicatedStorage.Shared.Core.JuiceMath)

local Juice = Knit.CreateController({
	Name = "Juice",
	_trauma = 0,
	_time = 0,
	_stop = nil :: JuiceMath.HitStop?,
	_frozen = {} :: { [AnimationTrack]: number },
	_stopGen = 0,
	_fovAt = nil :: number?,
	_fovAmount = 0,
	_flashes = {} :: { number },
	_flashFrame = nil :: Frame?,
	_stunGen = 0,
})

-- Cosmetics never break gameplay (standing rule 4): every effect fails inert, and says so.
local function safe(label: string, fn: () -> ())
	local ok, err = pcall(fn)
	if not ok then
		warn(`[Juice] {label} failed inert: {err}`)
	end
end

--- The player's feel settings, sanitised. Unset attributes take FeelConfig.Defaults.
function Juice:Options(): JuiceMath.FeelOptions
	local player = Players.LocalPlayer
	local d = FeelConfig.Defaults
	-- Names written by roblox-ui's settings page (SettingsController): one set for the whole game.
	local shake = player:GetAttribute("SettingShake")
	local reducedFlash = player:GetAttribute("SettingReducedFlash")
	local flash = if reducedFlash == nil then nil else not reducedFlash
	local reduce = player:GetAttribute("SettingReduceMotion")
	return JuiceMath.options(
		if shake == nil then d.Shake else shake,
		if flash == nil then d.Flashes else flash,
		if reduce == nil then d.ReduceMotion else reduce
	)
end

--- One call per landed hit: shake + hit-stop + FOV punch + flash, as the tier in FeelConfig says.
--- `models` are the characters to freeze (attacker and victim); omit for no hit-stop.
function Juice:Impact(tierName: string, models: { Model }?)
	local tier = FeelConfig.Tiers[tierName]
	if not tier then
		warn(`[Juice] unknown tier {tierName}`)
		return
	end
	self:Shake(tier.Trauma)
	if tier.HitStop > 0 and models then
		self:HitStop(tier.HitStop, models)
	end
	if tier.Fov > 0 then
		self:FovPunch(tier.Fov)
	end
	if tier.Flash then
		self:Flash()
	end
end

function Juice:Shake(trauma: number)
	self._trauma = JuiceMath.addTrauma(self._trauma, trauma)
end

--- Freeze the playing animation tracks of `models` for `seconds`. A hit during a freeze extends
--- it (JuiceMath.hitStopRequest); each track's speed is saved ONCE, when it is first frozen, and
--- only the newest request restores. Saving speed on every hit would save 0 from the first
--- freeze and leave the character frozen forever.
function Juice:HitStop(seconds: number, models: { Model })
	safe("hit-stop", function()
		local now = os.clock()
		local nextState =
			JuiceMath.hitStopRequest(self._stop, now, seconds, FeelConfig.HitStop.MaxChain)
		if nextState == nil or nextState == self._stop then
			return
		end
		self._stop = nextState
		for _, model in models do
			local animator = model:FindFirstChildWhichIsA("Animator", true)
			if animator and animator:IsA("Animator") then
				for _, track in animator:GetPlayingAnimationTracks() do
					if self._frozen[track] == nil then
						self._frozen[track] = track.Speed
						track:AdjustSpeed(0)
					end
				end
			end
		end
		self._stopGen += 1
		local gen = self._stopGen
		task.delay(nextState.endsAt - now, function()
			if gen == self._stopGen then
				self:_releaseHitStop()
			end
		end)
	end)
end

function Juice:_releaseHitStop()
	for track, speed in self._frozen do
		safe("hit-stop restore", function()
			track:AdjustSpeed(speed)
		end)
	end
	table.clear(self._frozen)
end

--- Widen the FOV by `degrees` and ease back. A punch during a punch keeps the bigger one and
--- never dips back to zero first.
function Juice:FovPunch(degrees: number)
	local cfg = FeelConfig.FovPunch
	local now = os.clock()
	local current = 0
	if self._fovAt then
		current = JuiceMath.fovPunch(now - self._fovAt, self._fovAmount, cfg.Attack, cfg.Release)
	end
	self._fovAmount = math.max(degrees, current)
	self._fovAt = if current > 0 then now - cfg.Attack else now
end

function Juice:_getFlashFrame(): Frame?
	if self._flashFrame and self._flashFrame.Parent then
		return self._flashFrame
	end
	local playerGui = Players.LocalPlayer:FindFirstChildOfClass("PlayerGui")
	if not playerGui then
		return nil
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = "JuiceFlash"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 50
	local frame = Instance.new("Frame")
	frame.Size = UDim2.fromScale(1, 1)
	frame.BorderSizePixel = 0
	frame.BackgroundTransparency = 1
	frame.Active = false
	frame.Parent = gui
	gui.Parent = playerGui
	self._flashFrame = frame
	return frame
end

--- One bright pop, at most FeelConfig.Flash.MaxPerSecond a second. With flashes OFF it becomes a
--- faint warm tint: the hit still reads, nothing bright fills the screen.
function Juice:Flash()
	safe("flash", function()
		local cfg = FeelConfig.Flash
		local now = os.clock()
		local allowed, kept = JuiceMath.flashAllowed(self._flashes, now, cfg.MaxPerSecond)
		self._flashes = kept
		if not allowed then
			return
		end
		table.insert(self._flashes, now)
		local frame = self:_getFlashFrame()
		if not frame then
			return
		end
		local bright = self:Options().flashes
		frame.BackgroundColor3 = if bright
			then Color3.new(1, 1, 1)
			else Color3.fromRGB(255, 214, 190)
		frame.BackgroundTransparency = if bright then cfg.Transparency else 0.9
		local info = TweenInfo.new(if bright then cfg.Seconds else cfg.Seconds * 2)
		TweenService:Create(frame, info, { BackgroundTransparency = 1 }):Play()
	end)
end

--- Apply a velocity change the SERVER decided, to this client's own character (the client owns
--- its character's physics, so a server-side push is overwritten). Validated and capped anyway.
function Juice:_onImpulse(payload: unknown)
	if typeof(payload) ~= "Vector3" then
		return
	end
	local dv = payload :: Vector3
	local speed = dv.Magnitude
	if speed ~= speed or speed == 0 then
		return
	end
	local cfg = FeelConfig.Knockback
	if speed > cfg.MaxSpeed then
		dv = dv.Unit * cfg.MaxSpeed
	end
	local char = Players.LocalPlayer.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	local humanoid = char and char:FindFirstChildOfClass("Humanoid")
	if not root or not root:IsA("BasePart") or not humanoid then
		return
	end
	-- A grounded Humanoid brakes scripted velocity (traps.md). Disable Running, with the restore
	-- scheduled BEFORE the impulse, so it happens even if the impulse code throws.
	self._stunGen += 1
	local gen = self._stunGen
	humanoid:SetStateEnabled(Enum.HumanoidStateType.Running, false)
	task.delay(cfg.StunSeconds, function()
		if gen == self._stunGen and humanoid.Parent then
			humanoid:SetStateEnabled(Enum.HumanoidStateType.Running, true)
		end
	end)
	root:ApplyImpulse(dv * root.AssemblyMass)
end

--- The camera layer: decays trauma in real time (hit-stop does not pause it) and returns this
--- frame's shake angles and FOV offset, scaled by the player's settings.
function Juice:_sample(dt: number): (number, number, number, number)
	local s = FeelConfig.Shake
	local opts = self:Options()
	self._trauma = JuiceMath.decayTrauma(self._trauma, dt, s.TraumaDecayPerSecond)
	self._time += dt
	local p, y, r = JuiceMath.shake(
		self._trauma,
		self._time,
		opts.shake,
		s.MaxPitch,
		s.MaxYaw,
		s.MaxRoll,
		s.Exponent,
		s.Frequency
	)
	local f = 0
	local at = self._fovAt
	if at then
		local cfg = FeelConfig.FovPunch
		local elapsed = os.clock() - at
		f = JuiceMath.fovPunch(elapsed, self._fovAmount, cfg.Attack, cfg.Release) * opts.motion
		if elapsed >= cfg.Attack + cfg.Release then
			self._fovAt = nil
		end
	end
	return p, y, r, f
end

function Juice:KnitStart()
	local okCam, camera = pcall(Knit.GetController, "GameCamera")
	if okCam then
		camera:SetLayer("Juice", function(dt: number)
			return self:_sample(dt)
		end)
	else
		warn("[Juice] no GameCamera controller: shake and FOV punch are off")
	end
	task.spawn(function()
		local impulse = Net.client("Impulse")
		if not impulse then
			return -- fail inert: no knockback, everything else still works
		end
		impulse.OnClientEvent:Connect(function(payload: unknown)
			self:_onImpulse(payload)
		end)
	end)
end

return Juice
