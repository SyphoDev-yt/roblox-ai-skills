-- Load pre-fractured props (fracture.py) into ReplicatedStorage.CutsceneFractures.<asset>.
-- Run through execute_luau in EDIT mode with the project served on BASE. Each chunk gets a clone
-- of the placed prop's SurfaceAppearance (the kit atlas), so chunks wear the real texture; each
-- template is normalised so its bounding box is the identity frame and WorldPivot sits there, so
-- the engine places it with one PivotTo(prop.CFrame).
local BASE = "http://127.0.0.1:8792"
local H = game:GetService("HttpService")
local IS = game:GetService("InsertService")
local RS = game:GetService("ReplicatedStorage")

local ids = H:JSONDecode(H:GetAsync(BASE .. "/fractures/ids.json?r=" .. os.clock()))
local root = RS:FindFirstChild("CutsceneFractures") or Instance.new("Folder")
root.Name = "CutsceneFractures"; root.Parent = RS

local function placedMesh(asset)
	for _, d in ipairs(workspace:GetDescendants()) do
		if d:IsA("MeshPart") and d.Name:find(asset, 1, true) and d:FindFirstChildOfClass("SurfaceAppearance") then
			return d
		end
	end
end

local out = {}
for asset, rec in pairs(ids) do
	local old = root:FindFirstChild(asset)
	if old and old:GetAttribute("AssetId") == rec.id then
		table.insert(out, asset .. " cached")
		continue
	end
	if old then old:Destroy() end
	local src = placedMesh(asset)
	local ok, res = pcall(function() return IS:LoadAsset(rec.id) end)
	if not ok then table.insert(out, asset .. " LOAD FAILED " .. tostring(res)); continue end
	local m = res:GetChildren()[1]
	m.Name = asset
	m.Parent = root
	res:Destroy()
	local n = 0
	for _, p in ipairs(m:GetDescendants()) do
		if p:IsA("BasePart") then
			n += 1
			p.Anchored = true; p.CanCollide = true; p.CanQuery = false; p.CanTouch = false
			if src then src:FindFirstChildOfClass("SurfaceAppearance"):Clone().Parent = p end
		end
	end
	local cf = m:GetBoundingBox()
	m:PivotTo(cf:Inverse() * m:GetPivot())
	m.WorldPivot = CFrame.new()
	m:SetAttribute("AssetId", rec.id)
	local _, sz = m:GetBoundingBox()
	table.insert(out, string.format("%s %d chunks bbox %s src %s", asset, n, tostring(sz), src and tostring(src.Size) or "NONE"))
end
game:GetService("Selection"):Set({})
return table.concat(out, "\n")
