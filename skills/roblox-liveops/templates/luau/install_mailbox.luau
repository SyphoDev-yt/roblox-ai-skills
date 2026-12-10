-- install_mailbox.luau - put the feedback mailbox INTO THE PLACE (edit mode).
-- (roblox-liveops. Rendered by `liveops.py mailbox --dir <game>`, which fills
-- the {{...}} values from design/liveops.json, then run through Studio MCP
-- execute_luau in EDIT mode and SAVE the place. Re-runnable: replaces by name.)
--
-- Scenery lives in the place, never built by a service at boot, and never inside
-- the Rojo-mounted Map (Rojo owns that subtree and would delete it on sync).
-- So it goes in Workspace.{{FOLDER}}, beside the map.

local NAME = "{{NAME}}"
local AT = Vector3.new({{X}}, {{Y}}, {{Z}})
local YAW = math.rad({{YAW}})
local PROMPT = "{{PROMPT}}"

local folder = workspace:FindFirstChild("{{FOLDER}}")
if not folder then
	folder = Instance.new("Folder")
	folder.Name = "{{FOLDER}}"
	folder.Parent = workspace
end
local old = folder:FindFirstChild(NAME)
if old then
	old:Destroy()
end

-- stand it on whatever is under AT (map floors are not flat)
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
params.FilterDescendantsInstances = { folder }
local hit = workspace:Raycast(AT + Vector3.new(0, 60, 0), Vector3.new(0, -200, 0), params)
local ground = if hit then hit.Position.Y else AT.Y
local base = CFrame.new(AT.X, ground, AT.Z) * CFrame.Angles(0, YAW, 0)

local model = Instance.new("Model")
model.Name = NAME

local function part(name: string, size: Vector3, offset: CFrame, colour: Color3, mat: Enum.Material, shape: Enum.PartType?)
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.CFrame = base * offset
	p.Color = colour
	p.Material = mat
	p.Anchored = true
	p.CanCollide = name == "Post"
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	if shape then
		p.Shape = shape
	end
	p.Parent = model
	return p
end

local WOOD = Color3.fromRGB(156, 104, 64)
local BOX = Color3.fromRGB(232, 92, 76)
local TRIM = Color3.fromRGB(255, 233, 196)
local FLAG = Color3.fromRGB(255, 196, 61)

part("Post", Vector3.new(0.6, 3.6, 0.6), CFrame.new(0, 1.8, 0), WOOD, Enum.Material.Wood)
local box = part("Box", Vector3.new(1.6, 1.3, 2.4), CFrame.new(0, 4.25, 0), BOX, Enum.Material.SmoothPlastic)
part("Roof", Vector3.new(2.4, 1.62, 1.62), CFrame.new(0, 4.9, 0) * CFrame.Angles(0, math.rad(90), 0), BOX, Enum.Material.SmoothPlastic, Enum.PartType.Cylinder)
part("Door", Vector3.new(1.3, 1.05, 0.1), CFrame.new(0, 4.3, -1.22), TRIM, Enum.Material.SmoothPlastic)
part("Slot", Vector3.new(0.8, 0.12, 0.12), CFrame.new(0, 4.55, -1.28), WOOD, Enum.Material.SmoothPlastic)
part("FlagPole", Vector3.new(0.12, 1.4, 0.12), CFrame.new(0.86, 4.9, 0.6), WOOD, Enum.Material.Wood)
part("Flag", Vector3.new(0.1, 0.5, 0.7), CFrame.new(0.86, 5.4, 0.3), FLAG, Enum.Material.SmoothPlastic)

local prompt = Instance.new("ProximityPrompt")
prompt.Name = "FeedbackPrompt"
prompt.ActionText = PROMPT
prompt.ObjectText = "Mailbox"
prompt.HoldDuration = 0
prompt.MaxActivationDistance = 10
prompt.RequiresLineOfSight = false
prompt.Parent = box

model.PrimaryPart = box
model.Parent = folder
print(`[Liveops] {NAME} installed at {math.floor(AT.X)}, {math.floor(ground)}, {math.floor(AT.Z)} in Workspace.{folder.Name}. SAVE THE PLACE.`)
