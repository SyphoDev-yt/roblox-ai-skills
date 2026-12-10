--!nocheck
-- Plays a cutscene once the player has spawned, then offers a menu to replay any cutscene in
-- the place. Cutscenes live in ReplicatedStorage.Cutscenes.<Name> (CutscenePlayer, CutsceneData,
-- VFXKit); the folder with attribute Autoplay = true plays on join (install.lua sets it).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ContentProvider = game:GetService("ContentProvider")
local Players = game:GetService("Players")

local lp = Players.LocalPlayer
local root = ReplicatedStorage:WaitForChild("Cutscenes")
local running = false

local function play(folder, onDone)
	if running then return end
	running = true
	local CutscenePlayer = require(folder:WaitForChild("CutscenePlayer"))
	local data = require(folder:WaitForChild("CutsceneData"))
	local p = CutscenePlayer.new(data)
	p:setup({ folder = folder })
	local list = {}
	for _, id in ipairs(data.images or {}) do local d = Instance.new("Decal"); d.Texture = id; table.insert(list, d) end
	pcall(ContentProvider.PreloadAsync, ContentProvider, list)
	p:play(function() running = false; if onDone then onDone() end end)
end

local menu
local function showMenu()
	if menu then menu:Destroy() end
	menu = Instance.new("ScreenGui")
	menu.Name = "CutsceneMenu"; menu.ResetOnSpawn = false
	local holder = Instance.new("Frame")
	holder.BackgroundTransparency = 1; holder.AnchorPoint = Vector2.new(0.5, 0)
	holder.Position = UDim2.new(0.5, 0, 0, 16); holder.Size = UDim2.fromOffset(600, 44); holder.Parent = menu
	local layout = Instance.new("UIListLayout")
	layout.FillDirection = Enum.FillDirection.Horizontal; layout.HorizontalAlignment = Enum.HorizontalAlignment.Center
	layout.Padding = UDim.new(0, 10); layout.Parent = holder
	for _, folder in ipairs(root:GetChildren()) do
		local b = Instance.new("TextButton")
		b.Text = "PLAY: " .. string.upper(folder.Name); b.Font = Enum.Font.GothamBold; b.TextSize = 16
		b.TextColor3 = Color3.new(1, 1, 1); b.BackgroundColor3 = Color3.fromRGB(230, 110, 30)
		b.AutomaticSize = Enum.AutomaticSize.X; b.Size = UDim2.fromOffset(0, 44); b.Parent = holder
		local pad = Instance.new("UIPadding"); pad.PaddingLeft = UDim.new(0, 16); pad.PaddingRight = UDim.new(0, 16); pad.Parent = b
		local c = Instance.new("UICorner"); c.CornerRadius = UDim.new(0, 8); c.Parent = b
		b.Activated:Connect(function()
			menu.Enabled = false
			play(folder, function() menu.Enabled = true end)
		end)
	end
	menu.Parent = lp:WaitForChild("PlayerGui")
end

if not lp.Character then lp.CharacterAdded:Wait() end
task.wait(1.5)
local auto
for _, f in ipairs(root:GetChildren()) do
	if f:GetAttribute("Autoplay") then auto = f end
end
if auto then play(auto, showMenu) else showMenu() end
