--!strict
-- Opens and closes every page, and knows the name of none of them.
--
-- The UI declares its own behaviour through ATTRIBUTES that ui_build.py emits:
--
--   ScreenGui  UIKind      = "hud" | "page"     "page" starts hidden
--   ScreenGui  Orientation = "landscape" | "portrait" | "sensor"   (optional)
--   Button     OpensPage   = "<ScreenGui name>" toggles that page
--   Button     ClosesPage  = true               closes the page it lives in
--   Button     GamepadKey  = "ButtonY" ...      a controller button that presses it
--   Button     NextUp / NextDown / NextLeft / NextRight = "<element name>"
--   Button     HoverScale, HoverRotate, HoverTime, HoverStyle   hover feedback
--   Button     PressScale, PressTime                            click pop
--   ScreenGui  OpenStyle ("pop" | "instant"), OpenFrom, OpenTime
--
-- MOTION IS DATA. The numbers come from the theme's "motion" block. A typical
-- hover grows a button to about 1.13x and tilts it 4 degrees in about 130ms, then
-- pops on click; many games open menus INSTANTLY. A page or button without
-- these attributes keeps the default pop.
--
-- So this file is a fixed part of the skill: add a page and a HUD button to the
-- spec and it works with no edit here. A table of page names in a script is the
-- thing that goes stale the first time somebody renames a screen.
--
-- ONE PAGE AT A TIME. Opening a page closes whatever else is open, because two
-- stacked modal windows over a HUD is how a UI stops being readable.
--
-- GAMEPAD (2026-12-02). Before this, only Escape closed a page: a console player
-- could not reach a page (no HUD button had a controller key), could not tell
-- what was focused, and could not back out. Now, from the rules in
-- gamedev-skills/awesome-gamedev-agent-skills game-ui-ux (Apache-2.0) mapped onto
-- the Roblox API (GuiService reference, read 2026-12-02):
--   * a page that opens while a gamepad is the last input SELECTS its first
--     control (GuiService:Select, smallest SelectionOrder), and never leaves the
--     player on a screen with nothing selected;
--   * focus is TRAPPED in the open window (SelectionGroup + SelectionBehavior
--     Stop), so the D-pad cannot wander onto the HUD underneath;
--   * ButtonB closes the top page (bound at high priority only while a page is
--     open, so B is free for the game otherwise); Escape still does too;
--   * a HUD button with GamepadKey opens its page from the controller;
--   * NextUp/Down/Left/Right attributes wire explicit neighbours by NAME where
--     the engine's geometric guess picks the wrong control;
--   * gaining selection plays the HOVER motion, so focus is visible.
--
-- ORIENTATION (2026-12-02). StarterGui.ScreenOrientation defaults to Sensor, so a
-- phone held upright shows the game in PORTRAIT. verify_ui judges a page on
-- landscape devices unless its spec says otherwise, so this locks the phone to
-- what the pages were checked at: LandscapeSensor unless a page declares
-- "portrait" or "sensor".

local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local player = Players.LocalPlayer
local gui = player:WaitForChild("PlayerGui") :: PlayerGui

local OPEN_TIME = 0.16
local CLOSE_TIME = 0.12
local OPEN_FROM = 0.85
local BACK_ACTION = "UIControllerBack"

local openPage: ScreenGui? = nil

local function pages(): { ScreenGui }
	local out = {}
	for _, child in ipairs(gui:GetChildren()) do
		if child:IsA("ScreenGui") and child:GetAttribute("UIKind") == "page" then
			table.insert(out, child)
		end
	end
	return out
end

-- The window inside a page, which is the thing that should scale and fade rather
-- than the ScreenGui, since a ScreenGui has no size of its own.
local function windowOf(page: ScreenGui): GuiObject?
	local canvas = page:FindFirstChild("CanvasFrame")
	if not canvas then
		return nil
	end
	for _, child in ipairs(canvas:GetChildren()) do
		if child:IsA("GuiObject") then
			return child
		end
	end
	return nil
end

local function setScale(window: GuiObject?, value: number)
	if not window then
		return
	end
	local scale = window:FindFirstChild("PageScale")
	if not scale then
		scale = Instance.new("UIScale")
		scale.Name = "PageScale"
		scale.Parent = window
	end
	local s = scale :: UIScale
	s.Scale = value
end

-- ------------------------------------------------------------------ gamepad focus

local function usingGamepad(): boolean
	local last = UserInputService:GetLastInputType()
	return last.Name:sub(1, 7) == "Gamepad"
end

-- The canvas, not the first child: a page with a scrim puts the dim frame first.
local function focusRoot(page: ScreenGui): GuiObject?
	local canvas = page:FindFirstChild("CanvasFrame")
	if canvas and canvas:IsA("GuiObject") then
		return canvas
	end
	return windowOf(page)
end

local function trapFocus(page: ScreenGui)
	local root = focusRoot(page)
	if not root then
		return
	end
	root.SelectionGroup = true
	root.SelectionBehaviorUp = Enum.SelectionBehavior.Stop
	root.SelectionBehaviorDown = Enum.SelectionBehavior.Stop
	root.SelectionBehaviorLeft = Enum.SelectionBehavior.Stop
	root.SelectionBehaviorRight = Enum.SelectionBehavior.Stop
end

local function focusPage(page: ScreenGui)
	if not usingGamepad() then
		return
	end
	local root = focusRoot(page)
	if root then
		GuiService:Select(root)
	end
end

local function releaseFocus(page: ScreenGui)
	local selected = GuiService.SelectedObject
	if selected and selected:IsDescendantOf(page) then
		GuiService.SelectedObject = nil
	end
end

local close: (page: ScreenGui?) -> ()

local function onBack(
	_: string,
	state: Enum.UserInputState,
	_: InputObject
): Enum.ContextActionResult
	if state == Enum.UserInputState.Begin and openPage then
		close(openPage)
		return Enum.ContextActionResult.Sink
	end
	return Enum.ContextActionResult.Pass
end

-- ------------------------------------------------------------------ open / close

close = function(page: ScreenGui?)
	if not page or not page.Enabled then
		return
	end
	releaseFocus(page)
	local window = windowOf(page)
	local scale = window and window:FindFirstChild("PageScale") :: UIScale?
	if scale and page:GetAttribute("OpenStyle") ~= "instant" then
		local tween = TweenService:Create(
			scale,
			TweenInfo.new(CLOSE_TIME, Enum.EasingStyle.Quad, Enum.EasingDirection.In),
			{ Scale = 0.85 }
		)
		tween.Completed:Connect(function()
			page.Enabled = false
		end)
		tween:Play()
	else
		page.Enabled = false
	end
	if openPage == page then
		openPage = nil
		ContextActionService:UnbindAction(BACK_ACTION)
	end
end

local function open(page: ScreenGui)
	if openPage and openPage ~= page then
		close(openPage)
	end
	local window = windowOf(page)
	openPage = page
	trapFocus(page)
	-- B backs out of a page. High priority and only while a page is open, so the
	-- button stays free for the game the rest of the time.
	ContextActionService:BindActionAtPriority(
		BACK_ACTION,
		onBack,
		false,
		Enum.ContextActionPriority.High.Value,
		Enum.KeyCode.ButtonB
	)
	if page:GetAttribute("OpenStyle") == "instant" then
		-- Many popular games open menus with
		-- no tween at all. Instant reads as responsive, not as unfinished.
		setScale(window, 1)
		page.Enabled = true
		focusPage(page)
		return
	end
	local from = page:GetAttribute("OpenFrom")
	local time = page:GetAttribute("OpenTime")
	setScale(window, if typeof(from) == "number" then from else OPEN_FROM)
	page.Enabled = true
	focusPage(page)
	local scale = window and window:FindFirstChild("PageScale") :: UIScale?
	if scale then
		-- Back easing is the standard Roblox "pop". Small overshoot, not a bounce.
		TweenService:Create(
			scale,
			TweenInfo.new(
				if typeof(time) == "number" then time else OPEN_TIME,
				Enum.EasingStyle.Back,
				Enum.EasingDirection.Out
			),
			{ Scale = 1 }
		):Play()
	end
end

local function toggle(name: string)
	local page = gui:FindFirstChild(name)
	if not page or not page:IsA("ScreenGui") then
		-- Loud, because a renamed page failing silently is the exact bug this
		-- attribute-driven design exists to avoid.
		warn(("[UI] no ScreenGui named %q to open"):format(name))
		return
	end
	if page.Enabled and openPage == page then
		close(page)
	else
		open(page)
	end
end

local function pageOf(instance: Instance): ScreenGui?
	local node: Instance? = instance
	while node do
		if node:IsA("ScreenGui") then
			return node
		end
		node = node.Parent
	end
	return nil
end

-- Hover and press feedback, read from attributes. Scale lives on a UIScale named
-- MotionScale so it never fights the page's PageScale or a layout's sizing;
-- rotation is the button's own Rotation, restored to whatever it started at.
local function easing(name: any): Enum.EasingStyle
	local ok, style = pcall(function()
		return (Enum.EasingStyle :: any)[name]
	end)
	return if ok and style then style else Enum.EasingStyle.Quad
end

local function wireMotion(button: GuiButton)
	local hoverScale = button:GetAttribute("HoverScale")
	local pressScale = button:GetAttribute("PressScale")
	if typeof(hoverScale) ~= "number" and typeof(pressScale) ~= "number" then
		return
	end
	local scale = button:FindFirstChild("MotionScale") :: UIScale?
	if not scale then
		local s = Instance.new("UIScale")
		s.Name = "MotionScale"
		s.Parent = button
		scale = s
	end
	local ms = scale :: UIScale
	local baseRotation = button.Rotation
	local hoverRotate = button:GetAttribute("HoverRotate")
	local hoverTime = button:GetAttribute("HoverTime")
	local info = TweenInfo.new(
		if typeof(hoverTime) == "number" then hoverTime else 0.1,
		easing(button:GetAttribute("HoverStyle")),
		Enum.EasingDirection.Out
	)
	local pressTime = button:GetAttribute("PressTime")
	local pressInfo = TweenInfo.new(
		if typeof(pressTime) == "number" then pressTime else 0.07,
		Enum.EasingStyle.Quad,
		Enum.EasingDirection.Out
	)
	local hovered = false

	local function rest()
		local target = if hovered and typeof(hoverScale) == "number" then hoverScale else 1
		local rot = if hovered and typeof(hoverRotate) == "number"
			then baseRotation + hoverRotate
			else baseRotation
		TweenService:Create(ms, info, { Scale = target }):Play()
		TweenService:Create(button, info, { Rotation = rot }):Play()
	end
	local function enter()
		hovered = true
		rest()
	end
	local function leave()
		hovered = false
		rest()
	end
	button.MouseEnter:Connect(enter)
	button.MouseLeave:Connect(leave)
	-- Gamepad focus is the controller's hover: show it the same way.
	button.SelectionGained:Connect(enter)
	button.SelectionLost:Connect(leave)
	if typeof(pressScale) == "number" then
		button.MouseButton1Down:Connect(function()
			TweenService:Create(ms, pressInfo, { Scale = pressScale }):Play()
		end)
		button.MouseButton1Up:Connect(rest)
	end
end

-- Explicit neighbours, by element NAME within the same ScreenGui. Resolved after
-- the whole tree exists, and again when a page is re-parented.
local NEXT_SIDES = { "Up", "Down", "Left", "Right" }

local function wireNeighbours(button: GuiButton)
	local page = pageOf(button)
	if not page then
		return
	end
	for _, side in ipairs(NEXT_SIDES) do
		local target = button:GetAttribute("Next" .. side)
		if typeof(target) == "string" then
			local found = page:FindFirstChild(target, true)
			if found and found:IsA("GuiObject") then
				(button :: any)["NextSelection" .. side] = found
			else
				warn(
					("[UI] %s: Next%s names %q, which is not in %s"):format(
						button.Name,
						side,
						target,
						page.Name
					)
				)
			end
		end
	end
end

-- GamepadKey: one action per key, so two buttons can never claim one key
-- silently - the second warns.
local boundKeys: { [string]: string } = {}

local function wireGamepadKey(button: GuiButton)
	local keyName = button:GetAttribute("GamepadKey")
	local opens = button:GetAttribute("OpensPage")
	if typeof(keyName) ~= "string" or typeof(opens) ~= "string" then
		return
	end
	local ok, keyCode = pcall(function()
		return (Enum.KeyCode :: any)[keyName]
	end)
	if not ok or not keyCode then
		warn(("[UI] %s: GamepadKey %q is not a KeyCode"):format(button.Name, keyName))
		return
	end
	if boundKeys[keyName] and boundKeys[keyName] ~= opens then
		warn(("[UI] %s and %s both claim %s"):format(boundKeys[keyName], opens, keyName))
		return
	end
	boundKeys[keyName] = opens
	ContextActionService:BindAction("UIOpen_" .. keyName, function(_, state, _)
		if state == Enum.UserInputState.Begin then
			toggle(opens)
			return Enum.ContextActionResult.Sink
		end
		return Enum.ContextActionResult.Pass
	end, false, keyCode)
end

local function wire(button: GuiButton)
	wireMotion(button)
	wireGamepadKey(button)
	task.defer(wireNeighbours, button)
	local opens = button:GetAttribute("OpensPage")
	if typeof(opens) == "string" then
		button.Activated:Connect(function()
			toggle(opens)
		end)
	end
	if button:GetAttribute("ClosesPage") == true then
		button.Activated:Connect(function()
			close(pageOf(button))
		end)
	end
end

local function bind(root: Instance)
	for _, descendant in ipairs(root:GetDescendants()) do
		if descendant:IsA("GuiButton") then
			wire(descendant)
		end
	end
	root.DescendantAdded:Connect(function(descendant)
		if descendant:IsA("GuiButton") then
			wire(descendant)
		end
	end)
end

-- Lock the orientation the pages were checked at (see the header).
local function lockOrientation()
	local wanted = "landscape"
	for _, child in ipairs(gui:GetChildren()) do
		local o = child:GetAttribute("Orientation")
		if o == "sensor" or (o == "portrait" and wanted ~= "sensor") then
			wanted = o
		end
	end
	gui.ScreenOrientation = if wanted == "sensor"
		then Enum.ScreenOrientation.Sensor
		elseif wanted == "portrait" then Enum.ScreenOrientation.Portrait
		else Enum.ScreenOrientation.LandscapeSensor
end

for _, page in ipairs(pages()) do
	page.Enabled = false
end
bind(gui)
lockOrientation()

-- Escape closes the top page. UserInputService, not ContextActionService, so the
-- default Roblox menu still opens when nothing of ours is up.
UserInputService.InputBegan:Connect(function(input, processed)
	if processed then
		return
	end
	if input.KeyCode == Enum.KeyCode.Escape and openPage then
		close(openPage)
	end
end)

-- Never leave an open page with nothing selected: picking the controller up
-- while a page is open focuses it, and so does selection being lost to nil
-- (the engine resets SelectedObject when it goes off screen).
UserInputService.LastInputTypeChanged:Connect(function()
	if openPage and usingGamepad() and GuiService.SelectedObject == nil then
		focusPage(openPage)
	end
end)
GuiService:GetPropertyChangedSignal("SelectedObject"):Connect(function()
	if openPage and usingGamepad() and GuiService.SelectedObject == nil then
		task.defer(function()
			if openPage and GuiService.SelectedObject == nil then
				focusPage(openPage)
			end
		end)
	end
end)

print(("[UI] ready: %d pages"):format(#pages()))
