--[[ Edit-mode frame preview. Run once through execute_luau (Edit) after install.lua; it defines:
  _G.CSR()     reload data + player from the installed ModuleScripts and pose the cast
  _G.CSF(t)    evaluate time t, set the edit camera FOV, return "shot [cam xyz] [look xyz] fov"
Then call the Studio MCP screen_capture with camera_position = cam and look_at_position = look.
(screen_capture cannot roll the camera: a Dutch angle previews level.) Preview mode skips GUI,
VFX, sounds and env presets; judge those on a recorded playtest. ]]
local NAME = "My Cutscene" -- the folder under ReplicatedStorage.Cutscenes
_G.CSR = function()
	local f = game.ReplicatedStorage.Cutscenes[NAME]
	if _G.CS then pcall(function() _G.CS:cleanup() end) end
	local old = workspace:FindFirstChild("CutscenePreview"); if old then old:Destroy() end
	local P = require(f.CutscenePlayer:Clone())
	local p = P.new(require(f.CutsceneData:Clone()))
	p:setup({ preview = true }); _G.CS = p
	_G.CSF = function(t)
		p:evaluate(t)
		workspace.CurrentCamera.FieldOfView = p.cameraFov
		local c, l = p.cameraCFrame.Position, p.cameraLook
		return string.format("%s [%.2f, %.2f, %.2f] [%.2f, %.2f, %.2f] fov %.1f", p.shotName, c.X, c.Y, c.Z, l.X, l.Y, l.Z, p.cameraFov)
	end
	return "preview ready"
end
-- Occlusion audit: for every shot, at 3 moments, raycast camera -> look target against the world
-- (not the cast). Prints shots where scenery sits between the lens and the subject. A city's
-- buildings blocked four shots of a city fight that looked fine as coordinates.
_G.CSO = function()
	local p = _G.CS
	local rp = RaycastParams.new()
	rp.FilterType = Enum.RaycastFilterType.Exclude
	rp.FilterDescendantsInstances = { p.live }
	local bad = {}
	for _, s in ipairs(p.data.camera) do
		for _, f in ipairs({ 0.1, 0.5, 0.9 }) do
			local t = s.t0 + (s.t1 - s.t0) * f
			p:evaluate(t)
			local c, l = p.cameraCFrame.Position, p.cameraLook
			local hit = workspace:Raycast(c, (l - c) * 0.92, rp)
			if hit then
				local who = hit.Instance:GetFullName():match("[^%.]+%.[^%.]+$") or hit.Instance.Name
				table.insert(bad, string.format("%s @%.2f blocked %.1f studs out by %s", s.name, t, (hit.Position - c).Magnitude, who))
				break
			end
		end
	end
	return #bad == 0 and "no shot is blocked" or table.concat(bad, "\n")
end
-- Cast audit: the same idea for the ACTORS. A character who has just landed, been knocked down or
-- is waiting for their next beat sits wherever their last key left them, and in one review three
-- of them stood between a lens and its subject or filled the frame from a stud away. For every shot
-- at 5 moments: an actor whose body is within 2 studs of the lens ("crowds"), or crosses the line
-- to the look point while not being the subject ("blocks"). The subject is whoever the look point
-- sits within 2.5 studs of.
_G.CSA = function()
	local p = _G.CS
	local bad, seen = {}, {}
	for _, s in ipairs(p.data.camera) do
		for _, f in ipairs({ 0.05, 0.3, 0.55, 0.8, 0.98 }) do
			local t = s.t0 + (s.t1 - s.t0) * f
			p:evaluate(t)
			local c, l = p.cameraCFrame.Position, p.cameraLook
			for name, a in pairs(p.actors) do
				local torso = a.model:FindFirstChild("Torso")
				if torso and not a.hidden and not seen[s.name .. name] then
					local parts = {}
					for _, d in ipairs(a.model:GetDescendants()) do
						if d:IsA("BasePart") and d.Name ~= "HumanoidRootPart" and d.Transparency < 0.9 then table.insert(parts, d) end
					end
					local subject = (torso.Position - l).Magnitude < 2.5
					local rp = RaycastParams.new()
					rp.FilterType = Enum.RaycastFilterType.Include
					rp.FilterDescendantsInstances = parts
					local near = math.huge
					for _, d in ipairs(parts) do
						local lp = d.CFrame:PointToObjectSpace(c)
						local h = d.Size / 2
						local q = Vector3.new(math.clamp(lp.X, -h.X, h.X), math.clamp(lp.Y, -h.Y, h.Y), math.clamp(lp.Z, -h.Z, h.Z))
						near = math.min(near, (lp - q).Magnitude)
					end
					local reason
					if near < 2.0 then
						reason = string.format("crowds the lens (%.1f studs)", near)
					elseif not subject then
						local len = (l - c).Magnitude - 2.5
						if len > 0 and workspace:Raycast(c, (l - c).Unit * len, rp) then reason = "blocks the subject" end
					end
					if reason then
						seen[s.name .. name] = true
						table.insert(bad, string.format("%s @%.2f: %s %s", s.name, t, name, reason))
					end
				end
			end
		end
	end
	return #bad == 0 and "no actor blocks a shot" or table.concat(bad, "\n")
end
_G.CSX = function() -- tidy up after previewing
	if _G.CS then pcall(function() _G.CS:cleanup() end) end
	_G.CS = nil
	workspace.CurrentCamera.FieldOfView = 70
	return "preview cleared"
end
return _G.CSR()
