--!nocheck
-- Inventory of a .rbxl / .rbxm: class histogram + tree. Reads only, runs nothing from the file.
-- usage: lune run tools/inventory.luau <file> <out.txt>
local fs = require("@lune/fs")
local roblox = require("@lune/roblox")
local process = require("@lune/process")

local path, outPath = process.args[1], process.args[2]
local raw = fs.readFile(path)
local roots
if path:match("%.rbxl$") then
	roots = roblox.deserializePlace(raw):GetChildren()
else
	roots = roblox.deserializeModel(raw)
end

local SKIP_SERVICES = {
	-- services with nothing of interest when empty
}
local hist = {}
local lines = {}
local total = 0
local VFX = {
	ParticleEmitter = true, Beam = true, Trail = true, PointLight = true, SpotLight = true, SurfaceLight = true,
	Highlight = true, MeshPart = true, SpecialMesh = true, Decal = true, Texture = true, SurfaceAppearance = true,
	Attachment = true, Sound = true, Animation = true, KeyframeSequence = true, CurveAnimation = true,
	Script = true, LocalScript = true, ModuleScript = true,
}

local function walk(inst, depth)
	total += 1
	hist[inst.ClassName] = (hist[inst.ClassName] or 0) + 1
	local kids = inst:GetChildren()
	if depth <= 6 then
		local extra = ""
		if inst.ClassName == "ParticleEmitter" then
			local ok, t = pcall(function() return inst.Texture end)
			extra = ok and ("  tex=" .. tostring(t)) or ""
		elseif inst.ClassName == "MeshPart" then
			local ok, t = pcall(function() return tostring(inst.MeshId) .. " tex=" .. tostring(inst.TextureID) .. " mat=" .. tostring(inst.Material) end)
			extra = ok and ("  mesh=" .. t) or ""
		elseif inst.ClassName == "SpecialMesh" then
			local ok, t = pcall(function() return tostring(inst.MeshId) .. " tex=" .. tostring(inst.TextureId) end)
			extra = ok and ("  mesh=" .. t) or ""
		elseif inst.ClassName == "Script" or inst.ClassName == "LocalScript" or inst.ClassName == "ModuleScript" then
			local ok, s = pcall(function() return #inst.Source end)
			extra = ok and ("  src=" .. s .. " chars") or ""
		elseif inst.ClassName == "Animation" then
			local ok, s = pcall(function() return tostring(inst.AnimationId) end)
			extra = ok and ("  id=" .. s) or ""
		end
		table.insert(lines, string.rep("  ", depth) .. inst.ClassName .. " '" .. inst.Name .. "' (" .. #kids .. ")" .. extra)
	end
	for _, k in ipairs(kids) do
		walk(k, depth + 1)
	end
end

for _, r in ipairs(roots) do
	-- skip empty services in a place file
	if #r:GetChildren() > 0 or not path:match("%.rbxl$") then
		walk(r, 0)
	end
end

local keys = {}
for k in pairs(hist) do table.insert(keys, k) end
table.sort(keys, function(a, b) return hist[a] > hist[b] end)
local head = { "FILE " .. path, "TOTAL " .. total, "CLASSES:" }
for _, k in ipairs(keys) do
	table.insert(head, string.format("  %-28s %d", k, hist[k]))
end
table.insert(head, "TREE (depth<=6):")
fs.writeFile(outPath, table.concat(head, "\n") .. "\n" .. table.concat(lines, "\n") .. "\n")
local short = {}
for i = 1, math.min(#keys, 14) do
	table.insert(short, keys[i] .. "=" .. hist[keys[i]])
end
print(string.format("%-44s total=%-6d %s", path:match("[^/\\]+$"), total, table.concat(short, " ")))
