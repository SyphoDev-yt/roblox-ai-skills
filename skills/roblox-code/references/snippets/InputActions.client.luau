--!strict
-- InputActions - gameplay reads ACTIONS ("Attack", "Dodge"), never keys. One Knit controller turns
-- keyboard/mouse, gamepad and touch into the same action presses, buffers presses, accumulates
-- look input for GameCamera, swaps touch buttons on PreferredInput, and rebinds at runtime.
-- COPY TO src/client/Controllers/InputActions.luau (drop ".client": Rojo makes a .client file a
-- LocalScript, and Knit.AddControllers only loads ModuleScripts).
-- Bindings are key NAMES in Config/FeelConfig.Input.Actions, so they save as plain strings.
-- Ideas ported from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), input-systems, and
-- TabooHarmony/roblox-brain (MIT), roblox-input (no code copied).

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Knit = require(ReplicatedStorage.Packages.Knit)
local Signal = require(ReplicatedStorage.Packages.Signal)
local FeelConfig = require(ReplicatedStorage.Shared.Config.FeelConfig)
local JuiceMath = require(ReplicatedStorage.Shared.Core.JuiceMath)

local CFG = FeelConfig.Input

export type Device = "KeyboardAndMouse" | "Gamepad" | "Touch"
type Binding = { Keys: { string }, Pad: { string }, Touch: boolean }

-- Keys Roblox keeps for itself (or uses by default). Binding gameplay to them fails or fights the
-- core UI, so Rebind refuses them.
local RESERVED = {
	Escape = true,
	F9 = true,
	F11 = true,
	F12 = true,
	Print = true,
	Slash = true,
	Tab = true,
	Backquote = true,
	Backspace = true,
	BackSlash = true,
	ButtonStart = true,
	ButtonSelect = true,
	LeftShift = true, -- shift lock, unless EnableMouseLockOption is off
}

local InputActions = Knit.CreateController({
	Name = "InputActions",
	Pressed = Signal.new(), -- (action: string)
	Released = Signal.new(), -- (action: string) - also fired on cancel
	DeviceChanged = Signal.new(), -- (device: Device)
	BindingsChanged = Signal.new(), -- (exported: { [string]: Binding }) - persist this
	Device = "KeyboardAndMouse" :: Device,
	_bindings = {} :: { [string]: Binding },
	_lookup = {} :: { [string]: string }, -- "Keys:E" / "Pad:ButtonX" -> action
	_held = {} :: { [string]: boolean },
	_buffered = {} :: { [string]: number },
	_enabled = true,
	_lookX = 0,
	_lookY = 0,
	_stickX = 0,
	_stickY = 0,
	_lookTouch = nil :: InputObject?,
	_touchOwner = {} :: { [InputObject]: string },
	_buttons = {} :: { [string]: TextButton },
	_gui = nil :: ScreenGui?,
	_capture = nil :: ((device: string, name: string) -> ())?,
})

local function nameOf(input: InputObject): string
	if input.KeyCode ~= Enum.KeyCode.None then
		return input.KeyCode.Name
	end
	return input.UserInputType.Name
end

local function deviceOf(input: InputObject): string?
	local t = input.UserInputType
	if t == Enum.UserInputType.Keyboard or t.Name:match("^MouseButton") then
		return "Keys"
	elseif t.Name:match("^Gamepad") then
		return "Pad"
	end
	return nil
end

local function validName(name: string): boolean
	local okKey = pcall(function()
		return (Enum.KeyCode :: any)[name]
	end)
	local okType = pcall(function()
		return (Enum.UserInputType :: any)[name]
	end)
	return okKey or okType
end

function InputActions:_rebuildLookup()
	table.clear(self._lookup)
	for action, b in self._bindings do
		for _, k in b.Keys do
			self._lookup["Keys:" .. k] = action
		end
		for _, k in b.Pad do
			self._lookup["Pad:" .. k] = action
		end
	end
end

-- A menu, a focused TextBox or gamepad UI selection means the press is for the UI, not the game.
local function uiOwnsInput(): boolean
	return UserInputService:GetFocusedTextBox() ~= nil
		or GuiService.MenuIsOpen
		or GuiService.SelectedObject ~= nil
end

function InputActions:_press(action: string)
	if not self._enabled or self._held[action] then
		return
	end
	self._held[action] = true
	self._buffered[action] = os.clock()
	self.Pressed:Fire(action)
end

function InputActions:_release(action: string)
	if not self._held[action] then
		return
	end
	self._held[action] = nil
	self.Released:Fire(action)
end

--- Release everything held and drop the buffer: on death, menu, cutscene, device change.
function InputActions:CancelAll()
	for action in self._held do
		self:_release(action)
	end
	table.clear(self._buffered)
	table.clear(self._touchOwner)
	self._lookTouch = nil
end

--- Menus and cutscenes call SetGameplayEnabled(false); it cancels held actions.
function InputActions:SetGameplayEnabled(enabled: boolean)
	self._enabled = enabled
	if not enabled then
		self:CancelAll()
	end
end

function InputActions:IsHeld(action: string): boolean
	return self._held[action] == true
end

--- True once if `action` was pressed within BufferSeconds; consumes the press. Combat code calls
--- this when the next move becomes legal, so a press slightly early still lands.
function InputActions:TakeBuffered(action: string): boolean
	local at = self._buffered[action]
	if at and os.clock() - at <= CFG.BufferSeconds then
		self._buffered[action] = nil
		return true
	end
	self._buffered[action] = nil
	return false
end

--- Look input since the last call, in degrees (yaw, pitch), already scaled per device. GameCamera
--- calls it once per frame; in Follow mode the stock camera reads look itself.
function InputActions:ConsumeLook(dt: number): (number, number)
	local look = CFG.Look
	local sx, sy = JuiceMath.radialDeadzone(self._stickX, self._stickY, CFG.StickDeadzone)
	local yaw = -self._lookX - sx * look.StickDegreesPerSecond * dt
	local pitch = -self._lookY + sy * look.StickDegreesPerSecond * dt
	self._lookX, self._lookY = 0, 0
	if look.InvertY then
		pitch = -pitch
	end
	return yaw, pitch
end

-- Rebinding --------------------------------------------------------------------------------------

--- Replace one device's binding for an action. Refuses unknown names, reserved keys and a key
--- already used by another action (returns that action's name so the UI can offer a swap).
function InputActions:Rebind(
	action: string,
	device: "Keys" | "Pad",
	names: { string }
): (boolean, string?)
	local b = self._bindings[action]
	if not b then
		return false, `unknown action {action}`
	end
	for _, name in names do
		if RESERVED[name] then
			return false, `{name} is reserved by Roblox`
		end
		if not validName(name) then
			return false, `{name} is not a key`
		end
		local owner = self._lookup[device .. ":" .. name]
		if owner and owner ~= action then
			return false, owner
		end
	end
	b[device] = table.clone(names)
	self:_rebuildLookup()
	self.BindingsChanged:Fire(self:Export())
	return true, nil
end

--- Listen for the next key/button of `device` and bind it. Releases, key repeat and stick noise
--- are ignored; Escape cancels. `done(ok, detail)` gets Rebind's result.
function InputActions:CaptureNext(
	action: string,
	device: "Keys" | "Pad",
	done: (boolean, string?) -> ()
)
	self:CancelAll()
	self._capture = function(d: string, name: string)
		if name == "Escape" then
			self._capture = nil
			done(false, "cancelled")
		elseif d == device then
			self._capture = nil
			done(self:Rebind(action, device, { name }))
		end
	end
end

function InputActions:Export(): { [string]: Binding }
	local out = {}
	for action, b in self._bindings do
		out[action] = { Keys = table.clone(b.Keys), Pad = table.clone(b.Pad), Touch = b.Touch }
	end
	return out
end

--- Load saved bindings over the defaults. Anything unknown or invalid is skipped with a warning,
--- never an error: an old save must not lock a player out of the game.
function InputActions:Import(saved: unknown)
	if typeof(saved) ~= "table" then
		return
	end
	for action, entry in saved :: { [any]: any } do
		if typeof(action) == "string" and self._bindings[action] and typeof(entry) == "table" then
			for _, device in { "Keys", "Pad" } do
				local list = entry[device]
				if typeof(list) == "table" then
					local ok, err = self:Rebind(action, device :: any, list)
					if not ok then
						warn(`[InputActions] saved {action}.{device} skipped: {err}`)
					end
				end
			end
		end
	end
end

-- Devices and touch buttons ---------------------------------------------------------------------

local function currentDevice(): Device
	local ok, preferred = pcall(function()
		return (UserInputService :: any).PreferredInput
	end)
	if ok and preferred then
		local name = preferred.Name
		if name == "Gamepad" or name == "Touch" then
			return name
		end
		return "KeyboardAndMouse"
	end
	-- Older clients without PreferredInput: fall back to the last input type.
	local last = UserInputService:GetLastInputType().Name
	if last:match("^Gamepad") then
		return "Gamepad"
	elseif last == "Touch" then
		return "Touch"
	end
	return "KeyboardAndMouse"
end

function InputActions:_buildTouchButtons()
	local player = Players.LocalPlayer
	local gui = Instance.new("ScreenGui")
	gui.Name = "ActionButtons"
	gui.ResetOnSpawn = false
	gui.Enabled = false
	gui.Parent = player:WaitForChild("PlayerGui")
	self._gui = gui
	local t = CFG.TouchButton
	local i = 0
	for action, b in self._bindings do
		if not b.Touch then
			continue
		end
		local col, row = i % 3, i // 3
		i += 1
		local button = Instance.new("TextButton")
		button.Name = action
		button.Text = action
		button.Size = UDim2.fromOffset(t.Size, t.Size)
		button.AnchorPoint = Vector2.new(1, 1)
		button.Position = UDim2.new(
			1,
			-(t.Margin + col * (t.Size + t.Gap)),
			1,
			-(t.Margin + row * (t.Size + t.Gap))
		)
		button.BackgroundTransparency = 0.35
		button.Parent = gui
		button.InputBegan:Connect(function(input: InputObject)
			if input.UserInputType == Enum.UserInputType.Touch then
				self._touchOwner[input] = action
				self:_press(action)
			end
		end)
		self._buttons[action] = button
	end
end

function InputActions:_setDevice(device: Device)
	if device == self.Device then
		return
	end
	self.Device = device
	self:CancelAll()
	if self._gui then
		self._gui.Enabled = device == "Touch"
	end
	self.DeviceChanged:Fire(device)
end

-- Lifecycle --------------------------------------------------------------------------------------

function InputActions:KnitInit()
	for action, b in CFG.Actions :: { [string]: Binding } do
		self._bindings[action] =
			{ Keys = table.clone(b.Keys), Pad = table.clone(b.Pad), Touch = b.Touch }
	end
	self:_rebuildLookup()
end

function InputActions:KnitStart()
	self:_buildTouchButtons()
	self.Device = currentDevice()
	if self._gui then
		self._gui.Enabled = self.Device == "Touch"
	end
	local ok, signal = pcall(function()
		return UserInputService:GetPropertyChangedSignal("PreferredInput" :: any)
	end)
	if ok then
		signal:Connect(function()
			self:_setDevice(currentDevice())
		end)
	else
		UserInputService.LastInputTypeChanged:Connect(function()
			self:_setDevice(currentDevice())
		end)
	end

	UserInputService.InputBegan:Connect(function(input: InputObject, processed: boolean)
		local d = deviceOf(input)
		if self._capture and d then
			self._capture(d, nameOf(input))
			return
		end
		if input.UserInputType == Enum.UserInputType.Touch and not processed then
			-- A finger on open screen (not a button, not the thumbstick) steers the camera.
			if self._lookTouch == nil then
				self._lookTouch = input
			end
			return
		end
		if processed or not d or uiOwnsInput() then
			return
		end
		local action = self._lookup[d .. ":" .. nameOf(input)]
		if action then
			self:_press(action)
		end
	end)

	UserInputService.InputEnded:Connect(function(input: InputObject)
		-- No processed check: a release must always land, or the action sticks down.
		local d = deviceOf(input)
		if d then
			local action = self._lookup[d .. ":" .. nameOf(input)]
			if action then
				self:_release(action)
			end
		end
	end)

	UserInputService.InputChanged:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseMovement then
			local look = CFG.Look
			self._lookX += input.Delta.X * look.MouseDegreesPerPixel
			self._lookY += input.Delta.Y * look.MouseDegreesPerPixel
		elseif input.KeyCode == Enum.KeyCode.Thumbstick2 then
			self._stickX, self._stickY = input.Position.X, input.Position.Y
		elseif input == self._lookTouch then
			local look = CFG.Look
			self._lookX += input.Delta.X * look.TouchDegreesPerPixel
			self._lookY += input.Delta.Y * look.TouchDegreesPerPixel
		end
	end)

	-- Touch ends are matched by InputObject, not by button: a finger that slides off a button
	-- still releases its action.
	UserInputService.TouchEnded:Connect(function(input: InputObject)
		local action = self._touchOwner[input]
		if action then
			self._touchOwner[input] = nil
			self:_release(action)
		end
		if input == self._lookTouch then
			self._lookTouch = nil
		end
	end)

	-- Death cancels everything held, so a charge cannot carry into the next life.
	local player = Players.LocalPlayer
	player.CharacterAdded:Connect(function()
		self:CancelAll()
	end)
	-- Focus lost (alt-tab) never sends InputEnded for held keys.
	UserInputService.WindowFocusReleased:Connect(function()
		self:CancelAll()
	end)
end

return InputActions
