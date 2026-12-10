--!strict
-- Player settings: accessibility and audio. One LocalScript, no page names.
--
-- THE CONTRACT IS PLAYER ATTRIBUTES. Anything that needs a setting reads an
-- attribute on Players.LocalPlayer and listens with GetAttributeChangedSignal;
-- nothing requires this script:
--
--   SettingShake          number 0..1    camera shake multiplier, 0 = off
--                                        (roblox-code's Juice reads it)
--   SettingReducedFlash   boolean        true = no full-screen flashes; flicker
--                                        dips stay partial (Juice, LightingDirector)
--   SettingTextScale      number 1..1.3  multiplies every UITextSizeConstraint
--   SettingMusic          number 0..1    Sfx.setVolume("Music", v)
--   SettingSFX            number 0..1    Sfx.setVolume("SFX", v)
--   SettingUI             number 0..1    Sfx.setVolume("UI", v)
--   SettingAmbience, SettingVoice        the same, if a page carries the rows
--
-- ReducedFlash (no "Setting" prefix) is MIRRORED from SettingReducedFlash,
-- because roblox-lighting's LightingDirector and roblox-weather's WeatherDirector
-- read that older name.
--
-- The settings page (scripts/settings_page.py) marks its controls with
-- attributes ui_build.py emits: a button with Setting = "<key>" flips a boolean
-- or, with SettingStep, steps a number; a label with SettingReadout = "<key>"
-- shows the value. The readout labels ship the "<unbound>" sentinel and are
-- found by the literal names in READOUTS, so verify_labels.py can see they are
-- bound.
--
-- DEFAULTS come from the player's ROBLOX settings the first time (GuiService
-- ReducedMotionEnabled and PreferredTextSize, read 2026-12-02), then from the
-- Player attribute if the server restored one, then from the Sfx mix.
--
-- PERSISTENCE is the game's job, as with Sfx. If ReplicatedStorage holds a
-- RemoteEvent named SaveSettings, every change is sent to it (debounced 2 s) as
-- { [key] = value }; the server saves it and, on the next join, sets the same
-- Player attributes BEFORE this script reads them. Attributes set here on the
-- client do not replicate and are lost on leave.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local player = Players.LocalPlayer
local gui = player:WaitForChild("PlayerGui") :: PlayerGui

type Spec = { kind: "bool" | "number", min: number, max: number, group: string? }

local SPECS: { [string]: Spec } = {
	SettingShake = { kind = "number", min = 0, max = 1 },
	SettingReducedFlash = { kind = "bool", min = 0, max = 1 },
	SettingTextScale = { kind = "number", min = 1, max = 1.3 },
	SettingMusic = { kind = "number", min = 0, max = 1, group = "Music" },
	SettingSFX = { kind = "number", min = 0, max = 1, group = "SFX" },
	SettingUI = { kind = "number", min = 0, max = 1, group = "UI" },
	SettingAmbience = { kind = "number", min = 0, max = 1, group = "Ambience" },
	SettingVoice = { kind = "number", min = 0, max = 1, group = "Voice" },
}

-- Literal names, so verify_labels.py finds every readout bound.
local READOUTS: { [string]: string } = {
	SettingShake = "SettingShakeReadout",
	SettingReducedFlash = "SettingReducedFlashReadout",
	SettingTextScale = "SettingTextScaleReadout",
	SettingMusic = "SettingMusicReadout",
	SettingSFX = "SettingSFXReadout",
	SettingUI = "SettingUIReadout",
	SettingAmbience = "SettingAmbienceReadout",
	SettingVoice = "SettingVoiceReadout",
}

-- roblox-sfx's Sfx module, wherever the project put it. Optional.
local Sfx: any = nil
do
	local found = ReplicatedStorage:FindFirstChild("Sfx", true)
	if found and found:IsA("ModuleScript") then
		local ok, mod = pcall(require, found)
		if ok then
			Sfx = mod
		end
	end
end

local TEXT_SIZE: { [string]: number } = {
	Medium = 1,
	Large = 1.15,
	Larger = 1.3,
	Largest = 1.3,
}

local function default(key: string): any
	local reduced = GuiService.ReducedMotionEnabled
	if key == "SettingShake" then
		return if reduced then 0 else 1
	elseif key == "SettingReducedFlash" then
		return reduced
	elseif key == "SettingTextScale" then
		return TEXT_SIZE[GuiService.PreferredTextSize.Name] or 1
	end
	local spec = SPECS[key]
	if Sfx and spec.group then
		local ok, v = pcall(Sfx.getVolume, spec.group)
		if ok and typeof(v) == "number" then
			return v
		end
	end
	return 1
end

local function clamp(key: string, value: any): any
	local spec = SPECS[key]
	if spec.kind == "bool" then
		return value == true
	end
	local n = if typeof(value) == "number" then value else spec.max
	-- Round to 2 places so repeated 0.1 steps never show "30.000000000000004%".
	return math.round(math.clamp(n, spec.min, spec.max) * 100) / 100
end

local function format(key: string, value: any): string
	if SPECS[key].kind == "bool" then
		return if value then "ON" else "OFF"
	end
	return ("%d%%"):format(math.round(value * 100))
end

-- ------------------------------------------------------------------ text scale

local function scaleOne(c: UITextSizeConstraint, scale: number)
	local base = c:GetAttribute("BaseMaxTextSize")
	if typeof(base) ~= "number" then
		base = c.MaxTextSize
		c:SetAttribute("BaseMaxTextSize", base)
	end
	c.MaxTextSize = math.floor((base :: number) * scale + 0.5)
end

local function textScale(): number
	local s = player:GetAttribute("SettingTextScale")
	return if typeof(s) == "number" then s else 1
end

local function applyTextScale(scale: number)
	for _, d in ipairs(gui:GetDescendants()) do
		if d:IsA("UITextSizeConstraint") then
			scaleOne(d, scale)
		end
	end
end

-- ------------------------------------------------------------------ persistence

local saveEvent = ReplicatedStorage:FindFirstChild("SaveSettings")
local pending = false

local function snapshot(): { [string]: any }
	local out = {}
	for key in pairs(SPECS) do
		out[key] = player:GetAttribute(key)
	end
	return out
end

local function queueSave()
	if pending or not (saveEvent and saveEvent:IsA("RemoteEvent")) then
		return
	end
	pending = true
	local remote = saveEvent :: RemoteEvent
	task.delay(2, function()
		pending = false
		remote:FireServer(snapshot())
	end)
end

-- ------------------------------------------------------------------ set / show

local function showReadouts(key: string, value: any)
	local name = READOUTS[key]
	for _, d in ipairs(gui:GetDescendants()) do
		if d:IsA("TextLabel") and (d.Name == name or d:GetAttribute("SettingReadout") == key) then
			d.Text = format(key, value)
		end
	end
end

local function apply(key: string, value: any)
	local spec = SPECS[key]
	if key == "SettingReducedFlash" then
		player:SetAttribute("ReducedFlash", value) -- the older name the directors read
	elseif key == "SettingTextScale" then
		applyTextScale(value)
	elseif spec.group and Sfx then
		pcall(Sfx.setVolume, spec.group, value)
	end
	showReadouts(key, value)
end

-- ONE path applies a value: the attribute's changed signal. So a change made
-- here, by the server (a restore that lands late) or by any other script lands
-- the same way, and nothing is applied twice.
for key in pairs(SPECS) do
	player:GetAttributeChangedSignal(key):Connect(function()
		local v = player:GetAttribute(key)
		local c = clamp(key, v)
		if v ~= c then
			player:SetAttribute(key, c)
			return
		end
		apply(key, v)
	end)
end

local function set(key: string, value: any, save: boolean)
	local v = clamp(key, value)
	if player:GetAttribute(key) == v then
		apply(key, v) -- no change, so no signal: apply directly
	else
		player:SetAttribute(key, v)
	end
	if save then
		queueSave()
	end
end

for key in pairs(SPECS) do
	local restored = player:GetAttribute(key)
	set(key, if restored ~= nil then restored else default(key), false)
end

-- ------------------------------------------------------------------ controls

local function wire(button: GuiButton)
	local key = button:GetAttribute("Setting")
	if typeof(key) ~= "string" then
		return
	end
	if not SPECS[key] then
		warn(("[Settings] %s: unknown setting %q"):format(button.Name, key))
		return
	end
	button.Activated:Connect(function()
		local current = player:GetAttribute(key)
		local step = button:GetAttribute("SettingStep")
		if SPECS[key].kind == "bool" then
			set(key, not current, true)
		elseif typeof(step) == "number" then
			set(key, (if typeof(current) == "number" then current else 0) + step, true)
		end
	end)
end

local function wireReadout(label: TextLabel)
	for key, name in pairs(READOUTS) do
		if label.Name == name or label:GetAttribute("SettingReadout") == key then
			label.Text = format(key, player:GetAttribute(key))
		end
	end
end

for _, d in ipairs(gui:GetDescendants()) do
	if d:IsA("GuiButton") then
		wire(d)
	elseif d:IsA("TextLabel") then
		wireReadout(d)
	end
end
gui.DescendantAdded:Connect(function(d)
	if d:IsA("GuiButton") then
		wire(d)
	elseif d:IsA("TextLabel") then
		wireReadout(d)
	elseif d:IsA("UITextSizeConstraint") then
		scaleOne(d, textScale())
	end
end)
