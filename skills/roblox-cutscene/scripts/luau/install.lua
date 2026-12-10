--[[ Install / update ONE cutscene in the open place. Run through execute_luau (Edit).
Serve the project folder first:  python -m http.server <port> --bind 127.0.0.1   (from the project root)
Set NAME (the cutscene's display name) and BASE, then re-run after every `python build/timeline.py`.

Creates ReplicatedStorage.Cutscenes.<NAME>.{CutscenePlayer, CutsceneData, VFXKit}, marks it
Autoplay (and clears Autoplay on the others), and installs StarterPlayerScripts.CutsceneBoot,
which plays the Autoplay cutscene on join and then shows a replay button for every cutscene.
Actors live in ReplicatedStorage.CutsceneActors (shared; keep names unique across cutscenes). ]]
local NAME = "My Cutscene"
local BASE = "http://127.0.0.1:8790/runtime/"
local H = game:GetService("HttpService")
local RS = game:GetService("ReplicatedStorage")
local root = RS:FindFirstChild("Cutscenes") or Instance.new("Folder")
root.Name = "Cutscenes"; root.Parent = RS
local folder = root:FindFirstChild(NAME) or Instance.new("Folder")
folder.Name = NAME; folder.Parent = root
for _, f in ipairs(root:GetChildren()) do f:SetAttribute("Autoplay", f == folder) end
local function put(parent, name, class, file, optional)
	local ok, src = pcall(H.GetAsync, H, BASE .. file .. "?r=" .. tostring(os.clock()))
	if not ok then
		if optional then return name .. " skipped" end
		error("fetch " .. file .. ": " .. tostring(src))
	end
	local s = parent:FindFirstChild(name)
	if not s or s.ClassName ~= class then
		if s then s:Destroy() end
		s = Instance.new(class); s.Name = name; s.Parent = parent
	end
	s.Source = src
	return name .. " " .. #src
end
local out = {
	put(folder, "CutscenePlayer", "ModuleScript", "CutscenePlayer.lua"),
	put(folder, "CutsceneData", "ModuleScript", "CutsceneData.lua"),
	put(folder, "VFXKit", "ModuleScript", "VFXKit.lua", true),
	put(game.StarterPlayer.StarterPlayerScripts, "CutsceneBoot", "LocalScript", "CutsceneBoot.client.lua"),
}
game:GetService("Selection"):Set({}) -- selection outlines show up in playtest recordings
return table.concat(out, ", ")
