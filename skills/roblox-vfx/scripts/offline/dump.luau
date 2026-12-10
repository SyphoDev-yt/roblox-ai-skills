--!nocheck
-- Full typed dump of a .rbxl / .rbxm for offline VFX study. Reads only; script sources are saved as text, never run.
-- usage: lune run tools/dump.luau <file> <out.json> <srcDir> <animOut.json>
local fs = require("@lune/fs")
local roblox = require("@lune/roblox")
local process = require("@lune/process")
local serde = require("@lune/serde")

local path, outPath, srcDir, animOut = process.args[1], process.args[2], process.args[3], process.args[4]
local raw = fs.readFile(path)
local roots
if path:match("%.rbxl$") then
	roots = roblox.deserializePlace(raw):GetChildren()
else
	roots = roblox.deserializeModel(raw)
end

local function r4(x)
	return math.floor(x * 10000 + 0.5) / 10000
end

local function cf(c)
	local ok, rx, ry, rz = pcall(function()
		return c:ToOrientation()
	end)
	if not ok then
		return { r4(c.X), r4(c.Y), r4(c.Z), 0, 0, 0 }
	end
	return { r4(c.X), r4(c.Y), r4(c.Z), r4(math.deg(rx)), r4(math.deg(ry)), r4(math.deg(rz)) }
end

local function enc(v)
	local t = typeof(v)
	if t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then return tostring(v) end
		return r4(v)
	elseif t == "string" then
		if utf8.len(v) == nil then return "<binary " .. #v .. " bytes>" end
		return v
	elseif t == "boolean" then
		return v
	elseif t == "buffer" then
		return "<buffer>"
	elseif t == "nil" then
		return nil
	elseif t == "EnumItem" then
		return { Enum = (tostring(v):gsub("^Enum%.", "")) }
	elseif t == "Vector3" then
		return { Vector3 = { r4(v.X), r4(v.Y), r4(v.Z) } }
	elseif t == "Vector2" then
		return { Vector2 = { r4(v.X), r4(v.Y) } }
	elseif t == "Color3" then
		return { Color3 = { r4(v.R), r4(v.G), r4(v.B) } }
	elseif t == "NumberRange" then
		return { NumberRange = { r4(v.Min), r4(v.Max) } }
	elseif t == "NumberSequence" then
		local kp = {}
		for _, k in ipairs(v.Keypoints) do
			table.insert(kp, { r4(k.Time), r4(k.Value), r4(k.Envelope) })
		end
		return { NumberSequence = kp }
	elseif t == "ColorSequence" then
		local kp = {}
		for _, k in ipairs(v.Keypoints) do
			table.insert(kp, { r4(k.Time), { r4(k.Value.R), r4(k.Value.G), r4(k.Value.B) } })
		end
		return { ColorSequence = kp }
	elseif t == "CFrame" then
		return { CFrame = cf(v) }
	elseif t == "UDim2" then
		return { UDim2 = { r4(v.X.Scale), v.X.Offset, r4(v.Y.Scale), v.Y.Offset } }
	elseif t == "Instance" then
		return { Ref = (utf8.len(v.Name) and v.Name or "<binary>") }
	end
	return { Other = t, s = tostring(v) }
end

local PE = {
	"Acceleration", "Brightness", "Color", "Drag", "EmissionDirection", "Enabled", "FlipbookFramerate",
	"FlipbookLayout", "FlipbookMode", "FlipbookStartRandom", "Lifetime", "LightEmission", "LightInfluence",
	"LockedToPart", "Orientation", "Rate", "RotSpeed", "Rotation", "Shape", "ShapeInOut", "ShapeStyle", "ShapePartial",
	"Size", "SpreadAngle", "Speed", "Squash", "Texture", "TimeScale", "Transparency", "VelocityInheritance",
	"ZOffset", "WindAffectsDrag",
}
local BASE = { "Size", "CFrame", "Color", "Material", "Transparency", "Reflectance", "Anchored", "CanCollide", "CastShadow" }
local function with(base, extra)
	local t = table.clone(base)
	for _, e in ipairs(extra) do table.insert(t, e) end
	return t
end
local PROPS = {
	ParticleEmitter = PE,
	Beam = { "Attachment0", "Attachment1", "Brightness", "Color", "CurveSize0", "CurveSize1", "Enabled", "FaceCamera",
		"LightEmission", "LightInfluence", "Segments", "Texture", "TextureLength", "TextureMode", "TextureSpeed",
		"Transparency", "Width0", "Width1", "ZOffset" },
	Trail = { "Attachment0", "Attachment1", "Brightness", "Color", "Enabled", "FaceCamera", "Lifetime", "LightEmission",
		"LightInfluence", "MaxLength", "MinLength", "Texture", "TextureLength", "TextureMode", "Transparency", "WidthScale" },
	PointLight = { "Brightness", "Color", "Enabled", "Range", "Shadows" },
	SpotLight = { "Brightness", "Color", "Enabled", "Range", "Angle", "Face", "Shadows" },
	SurfaceLight = { "Brightness", "Color", "Enabled", "Range", "Angle", "Face" },
	Highlight = { "FillColor", "FillTransparency", "OutlineColor", "OutlineTransparency", "DepthMode", "Enabled" },
	Attachment = { "CFrame" },
	Bone = { "CFrame" },
	Part = with(BASE, { "Shape" }),
	MeshPart = with(BASE, { "MeshId", "TextureID", "DoubleSided", "RenderFidelity" }),
	UnionOperation = BASE,
	WedgePart = BASE,
	SpecialMesh = { "MeshId", "TextureId", "Scale", "Offset", "MeshType", "VertexColor" },
	BlockMesh = { "Scale", "Offset" },
	Decal = { "Texture", "Color3", "Transparency", "Face", "ZIndex" },
	Texture = { "Texture", "Color3", "Transparency", "Face", "StudsPerTileU", "StudsPerTileV", "OffsetStudsU", "OffsetStudsV" },
	SurfaceAppearance = { "ColorMap", "NormalMap", "MetalnessMap", "RoughnessMap", "AlphaMode", "Color" },
	Sound = { "SoundId", "Volume", "PlaybackSpeed", "TimePosition", "Looped", "RollOffMaxDistance" },
	Animation = { "AnimationId" },
	BloomEffect = { "Intensity", "Size", "Threshold", "Enabled" },
	BlurEffect = { "Size", "Enabled" },
	ColorCorrectionEffect = { "Brightness", "Contrast", "Saturation", "TintColor", "Enabled" },
	DepthOfFieldEffect = { "FarIntensity", "FocusDistance", "InFocusRadius", "NearIntensity", "Enabled" },
	SunRaysEffect = { "Intensity", "Spread", "Enabled" },
	Atmosphere = { "Density", "Offset", "Color", "Decay", "Glare", "Haze" },
	Lighting = { "Ambient", "OutdoorAmbient", "Brightness", "ClockTime", "ExposureCompensation", "ColorShift_Top",
		"ColorShift_Bottom", "EnvironmentDiffuseScale", "EnvironmentSpecularScale", "GlobalShadows", "FogEnd", "FogColor" },
	ImageLabel = { "Image", "ImageColor3", "ImageTransparency", "Size", "Position", "ImageRectSize", "ImageRectOffset", "BackgroundTransparency", "ScaleType" },
	StringValue = { "Value" }, NumberValue = { "Value" }, IntValue = { "Value" }, BoolValue = { "Value" },
	Color3Value = { "Value" }, Vector3Value = { "Value" }, ObjectValue = { "Value" }, RayValue = {}, CFrameValue = { "Value" },
	Motor6D = { "C0", "C1", "Part0", "Part1" },
	Weld = { "C0", "C1", "Part0", "Part1" },
	WeldConstraint = { "Part0", "Part1" },
	Model = {}, Folder = {}, Configuration = {}, Tool = {}, Accessory = {},
	Script = {}, LocalScript = {}, ModuleScript = {},
	KeyframeSequence = { "Loop", "Priority" },
}

local records = {}
local anims = {}
local counts = { moonValues = 0, skipped = 0 }
local nextId = 0
local srcN = 0

local function safeName(s)
	return (s:gsub("[^%w%-_]", "_")):sub(1, 60)
end

local function dumpKeyframeSequence(ks, fullPath)
	local a = { path = fullPath, name = ks.Name, keyframes = {} }
	pcall(function() a.loop = ks.Loop end)
	pcall(function() a.priority = tostring(ks.Priority) end)
	for _, kf in ipairs(ks:GetChildren()) do
		if kf.ClassName == "Keyframe" then
			local k = { t = r4(kf.Time), name = kf.Name, poses = {}, markers = {} }
			local function walkPose(p, parentName)
				if p.ClassName == "Pose" then
					local entry = { part = p.Name, parent = parentName }
					pcall(function() entry.cf = cf(p.CFrame) end)
					pcall(function() entry.style = (tostring(p.EasingStyle):gsub("^Enum%.PoseEasingStyle%.", "")) end)
					pcall(function() entry.dir = (tostring(p.EasingDirection):gsub("^Enum%.PoseEasingDirection%.", "")) end)
					pcall(function() entry.w = r4(p.Weight) end)
					table.insert(k.poses, entry)
					for _, c in ipairs(p:GetChildren()) do walkPose(c, p.Name) end
				elseif p.ClassName == "KeyframeMarker" then
					local m = { name = p.Name }
					pcall(function() m.value = p.Value end)
					table.insert(k.markers, m)
				elseif p.ClassName == "NumberPose" then
					local entry = { part = p.Name, parent = parentName, number = true }
					pcall(function() entry.v = r4(p.Value) end)
					table.insert(k.poses, entry)
				else
					for _, c in ipairs(p:GetChildren()) do walkPose(c, parentName) end
				end
			end
			for _, c in ipairs(kf:GetChildren()) do walkPose(c, nil) end
			table.insert(a.keyframes, k)
		end
	end
	table.sort(a.keyframes, function(x, y) return x.t < y.t end)
	table.insert(anims, a)
end

local function walk(inst, parentId, parentPath, inMoon)
	nextId += 1
	local id = nextId
	local cls = inst.ClassName
	local nm = inst.Name
	if utf8.len(nm) == nil then nm = "<binary>" end
	local fullPath = parentPath == "" and nm or (parentPath .. "/" .. nm)
	if inst.Name == "MoonAnimator2Saves" then inMoon = true end

	if cls == "KeyframeSequence" then
		dumpKeyframeSequence(inst, fullPath)
		table.insert(records, { id = id, parent = parentId, class = cls, name = nm, path = fullPath, props = {} })
		return
	end
	if inMoon and cls ~= "Folder" and cls ~= "StringValue" then
		counts.moonValues += 1
		return
	end

	local list = PROPS[cls]
	if list then
		local rec = { id = id, parent = parentId, class = cls, name = nm, path = fullPath, props = {} }
		for _, p in ipairs(list) do
			local ok, v = pcall(function() return inst[p] end)
			if ok and v ~= nil then
				rec.props[p] = enc(v)
				if typeof(v) == "Instance" then
					-- keep the ref resolvable: full path is filled in by a second pass in python via name; store id later
					rec.props[p] = { Ref = enc(v.Name), RefParent = v.Parent and enc(v.Parent.Name) or nil }
				end
			end
		end
		local okA, attrs = pcall(function() return inst:GetAttributes() end)
		if okA and attrs and next(attrs) ~= nil then
			rec.attrs = {}
			for k, v in pairs(attrs) do rec.attrs[k] = enc(v) end
		end
		if cls == "Script" or cls == "LocalScript" or cls == "ModuleScript" then
			local okS, src = pcall(function() return inst.Source end)
			if okS and src and #src > 0 then
				srcN += 1
				local fname = string.format("%03d_%s.luau", srcN, safeName(inst.Name))
				fs.writeFile(srcDir .. "/" .. fname, "-- PATH: " .. fullPath .. "\n" .. src)
				rec.props.SourceFile = fname
				rec.props.SourceLen = #src
			end
		end
		table.insert(records, rec)
	else
		counts.skipped += 1
		counts[cls] = (counts[cls] or 0) + 1
	end
	for _, k in ipairs(inst:GetChildren()) do
		walk(k, id, fullPath, inMoon)
	end
end

if not fs.isDir(srcDir) then fs.writeDir(srcDir) end
for _, r in ipairs(roots) do
	walk(r, 0, "", false)
end
fs.writeFile(outPath, serde.encode("json", { file = path, records = records, counts = counts }))
fs.writeFile(animOut, serde.encode("json", anims))
print(string.format("%-40s records=%d anims=%d scripts=%d moonValues=%d", path:match("[^/\\]+$"), #records, #anims, srcN, counts.moonValues))
