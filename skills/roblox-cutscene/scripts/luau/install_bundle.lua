--[[ Install / update ONE cutscene from a bundle asset (scripts/make_bundle.py --upload): the route for
places where Studio cannot reach a localhost server. Does what install.lua + install_kits.lua do.
Run through execute_luau (Edit) with NAME (the cutscene's display name) and BUNDLE (the asset id).

Creates ReplicatedStorage.Cutscenes.<NAME>.{CutscenePlayer, CutsceneData, VFXKit, Kits, KitTemplates},
marks it Autoplay (clears it on the others), installs StarterPlayerScripts.CutsceneBoot, registers the
CutsceneFX / CutsceneCast collision groups, builds every kit template in EDIT mode. The loaded bundle
is deleted afterwards. ]]
local NAME = "My Cutscene"
local BUNDLE = 0
local HS = game:GetService("HttpService")
local RS = game:GetService("ReplicatedStorage")
local PS = game:GetService("PhysicsService")
local SES = game:GetService("ScriptEditorService")

local loaded = game:GetService("InsertService"):LoadAsset(BUNDLE)
local bundle = loaded:FindFirstChild("CutsceneBundle", true)
assert(bundle, "asset " .. BUNDLE .. " has no CutsceneBundle folder")
local function src(n)
	local m = bundle:FindFirstChild(n)
	return m and m.Source or nil
end
-- Source over 200,000 characters can only be set through ScriptEditorService (big kits run to 345 KB)
local function put(parent, name, class, source)
	local s = parent:FindFirstChild(name)
	if not s or s.ClassName ~= class then
		if s then s:Destroy() end
		s = Instance.new(class); s.Name = name; s.Parent = parent
	end
	if #source < 199000 then s.Source = source else SES:UpdateSourceAsync(s, function() return source end) end
	return s
end

local report = {}
local root = RS:FindFirstChild("Cutscenes") or Instance.new("Folder")
root.Name = "Cutscenes"; root.Parent = RS
local folder = root:FindFirstChild(NAME) or Instance.new("Folder")
folder.Name = NAME; folder.Parent = root
for _, f in ipairs(root:GetChildren()) do f:SetAttribute("Autoplay", f == folder) end
for _, n in ipairs({ "CutscenePlayer", "CutsceneData", "VFXKit" }) do
	local s = src(n)
	if s then put(folder, n, "ModuleScript", s); table.insert(report, n .. " " .. #s) end
end
put(game.StarterPlayer.StarterPlayerScripts, "CutsceneBoot", "LocalScript", src("CutsceneBoot"))

local kitNames = HS:JSONDecode(src("KitsJson") or "[]")
if #kitNames > 0 then
	for _, g in ipairs({ "CutsceneFX", "CutsceneCast" }) do
		if not PS:IsCollisionGroupRegistered(g) then PS:RegisterCollisionGroup(g) end
	end
	PS:CollisionGroupSetCollidable("CutsceneFX", "CutsceneCast", false)
	local ids = HS:JSONDecode(src("AssetIds"))
	local function sub(n)
		local f = folder:FindFirstChild(n) or Instance.new("Folder")
		f.Name = n; f.Parent = folder
		return f
	end
	local kits, templates = sub("Kits"), sub("KitTemplates")
	for _, name in ipairs(kitNames) do
		local s = src("Kit_" .. name)
		if not s then table.insert(report, name .. ": NOT IN BUNDLE"); continue end
		local old = kits:FindFirstChild(name)
		if old then old:Destroy() end
		local m = put(kits, name, "ModuleScript", s)
		local ok, kit = pcall(require, m)
		if not ok then table.insert(report, name .. ": REQUIRE ERROR " .. tostring(kit)); continue end
		local missing = {}
		for _, id in ipairs(kit.NEEDS.textures) do if not (ids.textures or {})[id] or ids.textures[id] == "" then table.insert(missing, id) end end
		for _, id in ipairs(kit.NEEDS.meshes) do if not (ids.meshes or {})[id] or ids.meshes[id] == "" then table.insert(missing, id) end end
		local oldT = templates:FindFirstChild(kit.NAME)
		if oldT then oldT:Destroy() end
		local okB, built = pcall(kit.buildTemplate, ids, templates)
		local fails = {}
		for k in pairs(kit.PROP_FAILS or {}) do table.insert(fails, k) end
		table.insert(report, string.format("%s: %s, %s instances, missing [%s], unsettable [%s], DURATION %s",
			name, okB and "built" or ("BUILD ERROR " .. tostring(built)), okB and #built:GetDescendants() or "-",
			table.concat(missing, ", "), table.concat(fails, ", "), tostring(kit.DURATION)))
	end
end
loaded:Destroy()
game:GetService("Selection"):Set({})
return table.concat(report, "\n")
