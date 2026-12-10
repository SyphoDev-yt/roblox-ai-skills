--[[ Install the roblox-vfx Studio kits ONE cutscene plays. Run through execute_luau (Edit), after
install.lua and after every `python build/timeline.py` that changes which kits are used.
Serve the project ROOT (python -m http.server <port> --bind 127.0.0.1) and set NAME and BASE:

  runtime/kits.json        written by sc.emit(): the kit names the timeline's fxkit() calls use
  kits/<name>.luau         the kit (node sim/studio_kit.js effects/<e>.json kits/), copied in by scripts/kits.py
  kits/asset_ids.json      {"textures": {"sim:x": "rbxassetid://N"}, "meshes": {...}} (MESH ids, not model ids)

Creates ReplicatedStorage.Cutscenes.<NAME>.Kits.<name> (fresh ModuleScripts: require() never returns
a stale copy) and builds each template into ReplicatedStorage.Cutscenes.<NAME>.KitTemplates with
kit.buildTemplate (EDIT mode only: a game script may not write MeshPart.MeshId or
SurfaceAppearance.ColorMap). Registers the CutsceneFX / CutsceneCast collision groups (kit parts never
touch the cast). Prints, per kit: built / missing asset ids / unsettable properties / DURATION. ]]
local NAME = "My Cutscene"
local BASE = "http://127.0.0.1:8790/"
local HS = game:GetService("HttpService")
local RS = game:GetService("ReplicatedStorage")
local PS = game:GetService("PhysicsService")
local function get(path) return HS:GetAsync(BASE .. path .. "?r=" .. tostring(os.clock()), true) end

local folder = RS:WaitForChild("Cutscenes"):FindFirstChild(NAME)
assert(folder, "run install.lua for " .. NAME .. " first")
for _, g in ipairs({ "CutsceneFX", "CutsceneCast" }) do
	if not PS:IsCollisionGroupRegistered(g) then PS:RegisterCollisionGroup(g) end
end
PS:CollisionGroupSetCollidable("CutsceneFX", "CutsceneCast", false)

local names = HS:JSONDecode(get("runtime/kits.json"))
if #names == 0 then return "no kits in runtime/kits.json" end
local ids = HS:JSONDecode(get("kits/asset_ids.json"))
local function sub(parent, n)
	local f = parent:FindFirstChild(n) or Instance.new("Folder")
	f.Name = n; f.Parent = parent
	return f
end
local kits, templates = sub(folder, "Kits"), sub(folder, "KitTemplates")
local report = {}
for _, name in ipairs(names) do
	local src = get("kits/" .. name .. ".luau")
	local fn, cerr = loadstring(src)
	if not fn then table.insert(report, name .. ": COMPILE ERROR " .. tostring(cerr)); continue end
	local old = kits:FindFirstChild(name)
	if old then old:Destroy() end
	local m = Instance.new("ModuleScript"); m.Name = name; m.Parent = kits
	-- a script can't assign a Source of 200,000+ characters; ScriptEditorService can
	game:GetService("ScriptEditorService"):UpdateSourceAsync(m, function() return src end)
	local kit = require(m)
	local missing = {}
	for _, id in ipairs(kit.NEEDS.textures) do if not (ids.textures or {})[id] or ids.textures[id] == "" then table.insert(missing, id) end end
	for _, id in ipairs(kit.NEEDS.meshes) do if not (ids.meshes or {})[id] or ids.meshes[id] == "" then table.insert(missing, id) end end
	local oldT = templates:FindFirstChild(kit.NAME)
	if oldT then oldT:Destroy() end
	local ok, built = pcall(kit.buildTemplate, ids, templates)
	local fails = {}
	for k in pairs(kit.PROP_FAILS or {}) do table.insert(fails, k) end
	table.insert(report, string.format("%s: %s, %s instances, missing [%s], unsettable [%s], DURATION %s",
		name, ok and "built" or ("BUILD ERROR " .. tostring(built)), ok and #built:GetDescendants() or "-",
		table.concat(missing, ", "), table.concat(fails, ", "), tostring(kit.DURATION)))
end
game:GetService("Selection"):Set({})
return table.concat(report, "\n")
