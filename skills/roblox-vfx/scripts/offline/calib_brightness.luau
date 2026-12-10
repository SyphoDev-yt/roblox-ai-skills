-- CALIBRATION (2026-11-28, not yet run): what Studio draws for Brightness above 1 and negative LightEmission.
-- Run in a BLANK baseplate (edit mode, command bar or execute_luau), never in a real game place.
-- It builds Workspace.__VFXCalib: 2 colours x 4 LightEmission rows x 6 Brightness columns of ONE frozen particle each,
-- over a dark and a light backdrop. Capture from the camera printed at the end, then render sim/effects/calib_brightness.json
-- at t = 0.5 with the same camera and compare cell by cell. Remove with: workspace.__VFXCalib:Destroy()
local BR = { 1, 3, 5, 10, 25, 40 }
local LE = { 0, 0.5, 1, -1 }
local COL = { Color3.new(0.66, 0.37, 1), Color3.new(1, 0.42, 0.12) }
local old = workspace:FindFirstChild("__VFXCalib")
if old then old:Destroy() end
local root = Instance.new("Folder")
root.Name = "__VFXCalib"
local ORIGIN = Vector3.new(0, 520, 0)
for half, shade in ipairs({ Color3.fromRGB(28, 28, 32), Color3.fromRGB(215, 215, 220) }) do
	local back = Instance.new("Part")
	back.Anchored, back.CanCollide, back.Material, back.Color = true, false, Enum.Material.SmoothPlastic, shade
	back.Size = Vector3.new(#BR * 5 + 4, #LE * 5 * #COL + 4, 1)
	back.CFrame = CFrame.new(ORIGIN + Vector3.new((half - 1.5) * (#BR * 5 + 4), 0, -3))
	back.Name = half == 1 and "Dark" or "Light"
	back.Parent = root
	for ci, col in ipairs(COL) do
		for li, le in ipairs(LE) do
			for bi, br in ipairs(BR) do
				local p = Instance.new("Part")
				p.Anchored, p.CanCollide, p.Transparency, p.Size = true, false, 1, Vector3.new(0.2, 0.2, 0.2)
				local row = (ci - 1) * #LE + li
				p.CFrame = CFrame.new(back.Position + Vector3.new((bi - (#BR + 1) / 2) * 5, ((#LE * #COL + 1) / 2 - row) * 5, 3))
				p.Name = string.format("c%d_le%s_b%d", ci, tostring(le), br)
				local e = Instance.new("ParticleEmitter")
				e.Texture = "rbxasset://textures/particles/smoke_main.dds"
				e.Color = ColorSequence.new(col)
				e.Size = NumberSequence.new(2)
				e.Transparency = NumberSequence.new(0)
				e.Lifetime = NumberRange.new(5)
				e.Speed = NumberRange.new(0)
				e.Rate, e.LightInfluence, e.LightEmission, e.Brightness = 0, 0, le, br
				e.Rotation = NumberRange.new(0)
				e.Parent = p
				p.Parent = root
			end
		end
	end
end
root.Parent = workspace
task.wait(0.2)
for _, e in ipairs(root:GetDescendants()) do
	if e:IsA("ParticleEmitter") then e:Emit(1) end
end
task.wait(0.5)
for _, e in ipairs(root:GetDescendants()) do
	if e:IsA("ParticleEmitter") then e.TimeScale = 0 end
end
return "calib built: camera at " .. tostring(ORIGIN + Vector3.new(0, 0, 70)) .. " looking at " .. tostring(ORIGIN) .. " (rows: colour 1 LE 0,0.5,1,-1 then colour 2; columns Brightness 1,3,5,10,25,40)"
