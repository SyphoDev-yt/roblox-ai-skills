--!nocheck
-- Quick warm for a roblox-vfx Studio kit (from a single-move Studio port, 2026-11-08).
-- Fresh MeshPart + SurfaceAppearance pairs draw pale, and particle textures hitch, the first time they are on
-- screen. Instead of a whole hidden play-through (13 s of black that reads as a broken screen), draw every mesh and
-- every emitter texture of the kit ONCE, for a few frames, behind a title card. Call after ContentProvider preload.
--
--   local warm = require(path.to.warm_kit)
--   warm(template, ORIGIN * CFrame.new(0, 400, 0), workspace.CurrentCamera)   -- camera must be free to take over
--
-- The 3D view still renders behind an opaque ScreenGui frame, so this works under the title card.
local RunService = game:GetService("RunService")

return function(template: Instance, base: CFrame, cam: Camera, frames: number?)
	local holder = Instance.new("Model")
	holder.Name = "KitWarm"
	local cols, i = 16, 0
	local function slot()
		local x, y = i % cols, i // cols
		i += 1
		return base * CFrame.new((x - cols / 2) * 5, -y * 5, 0)
	end
	local seenTex = {}
	for _, d in template:GetDescendants() do
		if d:IsA("MeshPart") then
			local c = d:Clone()
			for _, k in c:GetChildren() do if not k:IsA("SurfaceAppearance") then k:Destroy() end end
			c.Anchored = true; c.CanCollide = false; c.CanQuery = false; c.CanTouch = false
			c.Transparency = 0
			c.Size = c.Size * math.min(1, 4 / math.max(c.Size.Magnitude, 0.01))
			c.CFrame = slot()
			c.Parent = holder
		elseif d:IsA("ParticleEmitter") then
			local t = d.Texture
			if t ~= "" and not seenTex[t] then
				seenTex[t] = true
				local p = Instance.new("Part")
				p.Anchored = true; p.CanCollide = false; p.CanQuery = false; p.CanTouch = false
				p.Transparency = 1; p.Size = Vector3.one
				p.CFrame = slot()
				local e = d:Clone()
				for _, k in e:GetChildren() do k:Destroy() end
				e.Enabled = false; e.Rate = 0; e.Speed = NumberRange.new(0); e.Acceleration = Vector3.zero
				e.Lifetime = NumberRange.new(1); e.Size = NumberSequence.new(3); e.Transparency = NumberSequence.new(0)
				e.LockedToPart = true
				e.Parent = p
				p.Parent = holder
			end
		end
	end
	holder.Parent = workspace
	for _, e in holder:GetDescendants() do if e:IsA("ParticleEmitter") then e:Emit(1) end end
	cam.CameraType = Enum.CameraType.Scriptable
	local rows = math.max(1, math.ceil(i / cols))
	local mid = base * CFrame.new(0, -(rows - 1) * 2.5, 0)
	cam.FieldOfView = 70
	cam.CFrame = CFrame.lookAt((mid * CFrame.new(0, 0, math.max(cols, rows) * 5)).Position, mid.Position)
	for _ = 1, (frames or 8) do RunService.RenderStepped:Wait() end
	holder:Destroy()
end
