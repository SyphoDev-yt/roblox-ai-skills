-- SmearFX v2: a one-frame smear made from the limb's OWN look (client side).
--
-- On the fast frame of a move the limb is hidden and a "strip stack" is shown where it travels: thin strips along
-- the limb's direction on screen, each stretched to its own length, with stepped tips and an ink outline (the same
-- drawing as the Blender study). Each strip is a slice of a stretched copy of the real limb, rendered in a
-- ViewportFrame, so skin, shirt sleeve and colours come from the character itself: nothing to set up per avatar.
--
-- It is a SurfaceGui on an invisible card that faces the camera and is turned to the streak's angle in 3D, so the
-- GUI itself is never rotated (Roblox does not clip rotated GUI) and it works from any camera.
--
--   local smear = SmearFX.prepare({ limb = character["Right Arm"], character = character })  -- at the wind-up
--   track:GetMarkerReachedSignal("Smear"):Connect(function()
--       smear.play()
--   end)

local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")

local SmearFX = {}

local function hull(pts) -- convex hull of { {u, v}, ... } (monotone chain)
	table.sort(pts, function(a, b)
		return a[1] < b[1] or (a[1] == b[1] and a[2] < b[2])
	end)
	local function cross(o, a, b)
		return (a[1] - o[1]) * (b[2] - o[2]) - (a[2] - o[2]) * (b[1] - o[1])
	end
	local h = {}
	for i = 1, #pts do
		while #h >= 2 and cross(h[#h - 1], h[#h], pts[i]) <= 0 do
			table.remove(h)
		end
		table.insert(h, pts[i])
	end
	local t = #h + 1
	for i = #pts - 1, 1, -1 do
		while #h >= t and cross(h[#h - 1], h[#h], pts[i]) <= 0 do
			table.remove(h)
		end
		table.insert(h, pts[i])
	end
	table.remove(h)
	return h
end

local function interval(h, v) -- where the line v = const crosses the hull: first and last u
	local a, b = math.huge, -math.huge
	for i = 1, #h do
		local p, q = h[i], h[i % #h + 1]
		if (v - p[2]) * (v - q[2]) <= 0 and math.abs(q[2] - p[2]) > 1e-9 then
			local u = p[1] + (v - p[2]) / (q[2] - p[2]) * (q[1] - p[1])
			a, b = math.min(a, u), math.max(b, u)
		end
	end
	if a > b then
		return nil
	end
	return a, b
end

-- INK AND THE BODY. The ink line is only wanted against the background. Where a drawing lies over the character
-- (torso, head, a limb still on screen) the ink is cut, so the drawing reads as part of the body, not a sticker.
-- cover = list of BaseParts or { cf = CFrame, size = Vector3 }: their outlines, as the camera sees them, on the
-- drawing's own plane (through `origin`, axes X / Y).
local function coverHulls(cover, origin, X, Y)
	local hulls = {}
	if not cover then
		return hulls
	end
	local cam = workspace.CurrentCamera
	local look, eye = cam.CFrame.LookVector, cam.CFrame.Position
	local d0 = (origin - eye):Dot(look)
	for _, c in cover do
		local isPart = typeof(c) == "Instance"
		local cf = isPart and c.CFrame or c.cf
		local hs = (isPart and c.Size or c.size) / 2
		local pts = {}
		for sx = -1, 1, 2 do
			for sy = -1, 1, 2 do
				for sz = -1, 1, 2 do
					local p = cf * Vector3.new(sx * hs.X, sy * hs.Y, sz * hs.Z)
					local dp = (p - eye):Dot(look)
					if dp > 0.1 then
						local q = eye + (p - eye) * (d0 / dp) - origin
						table.insert(pts, { q:Dot(X), q:Dot(Y) })
					end
				end
			end
		end
		if #pts >= 3 then
			table.insert(hulls, hull(pts))
		end
	end
	return hulls
end

-- the part of an ink bar [l, r] on the line v that is NOT over the body (nil = all of it is)
local function clipInk(hulls, l, r, v)
	for _, h in hulls do
		local a, b = interval(h, v)
		if a and b > l and a < r then
			if a <= l + 0.02 and b >= r - 0.02 then
				return nil
			elseif b >= r - 0.02 then
				r = a
			else
				l = b
			end
		end
	end
	if r - l < 0.01 then
		return nil
	end
	return l, r
end


-- o.limb       BasePart; its local -Y end is the fist / foot
-- o.character  Model the limb belongs to (its Shirt / Pants / BodyColors are copied so clothing shows)
-- o.hide       parts made invisible while the smear shows (default: the limb and the parts inside it)
-- o.hold       seconds on screen (default 1/30)
-- o.cframe     function returning the CFrame to draw the limb at (default: where it is each frame)
-- o.ink        outline thickness in studs, 0 = none (default 0.04);  o.inkColor
-- o.cover      parts the ink is cut over (the torso, the head): see INK AND THE BODY
-- o.seed       number
-- prepare(o) at the wind-up returns a handle: handle.play() on the marker (yields, returns stats), handle.destroy().
function SmearFX.prepare(o)
	local limb = o.limb
	local cam = workspace.CurrentCamera
	local hold = o.hold or (1 / 30)
	local ink = o.ink or 0.04
	local inkColor = o.inkColor or Color3.fromRGB(22, 23, 33)
	local width = o.width or math.max(limb.Size.X, limb.Size.Z)
	local half = limb.Size.Y / 2
	local rng = Random.new(o.seed or math.floor(os.clock() * 1000))
	local getCF = o.cframe or function()
		return limb.CFrame
	end
	local SHARP, ROWS = 0.4, 3

	-- the strips (numbers from the Blender drawing): thickness 0.07-0.17 of the limb's width, pushed back past the
	-- shoulder by 0.4-1.15 limb lengths and past the fist by 0.02-0.26
	local strips = {}
	local v = -width / 2
	while v < width / 2 - 0.02 do
		local h = math.min(rng:NextNumber(0.07, 0.17) * width, width / 2 - v)
		table.insert(strips, { v0 = v, v1 = v + h, trail = rng:NextNumber(0.4, 1.15), lead = rng:NextNumber(0.02, 0.26), tip = rng:NextNumber(0.2, 0.8) })
		v += h
	end
	local maxTrail, maxLead = 0, 0
	for _, s in strips do
		maxTrail, maxLead = math.max(maxTrail, s.trail), math.max(maxLead, s.lead)
	end

	local card = Instance.new("Part")
	card.Name = "SmearCard"
	card.Anchored, card.CanCollide, card.CanQuery, card.CanTouch, card.CastShadow = true, false, false, false, false
	card.Transparency = 1
	local gui = Instance.new("SurfaceGui")
	gui.Face = Enum.NormalId.Back
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 120
	gui.ClipsDescendants = false
	gui.ResetOnSpawn = false
	gui.Adornee = card
	-- in PlayerGui, adorned to the card: a ViewportFrame draws NOTHING in a SurfaceGui parented in the world
	gui.Parent = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui")
	local inkLayer = Instance.new("Frame")
	inkLayer.BackgroundTransparency, inkLayer.Size, inkLayer.ZIndex = 1, UDim2.fromScale(1, 1), 1
	inkLayer.Parent = gui
	local fillLayer = inkLayer:Clone()
	fillLayer.ZIndex = 2
	fillLayer.Parent = gui

	local clothed = false
	local function copyOfLimb(stretch)
		local m = Instance.new("Model")
		local p = limb:Clone()
		local kids = {} -- parts riding inside the limb (a sleeve, a glove) stretch with it
		for _, c in p:GetDescendants() do
			if c:IsA("JointInstance") or c:IsA("Constraint") or c:IsA("BaseScript") then
				c:Destroy()
			elseif c:IsA("BasePart") then
				local rel = p.CFrame:ToObjectSpace(c.CFrame)
				c.Anchored = true
				c.Size = c.Size * Vector3.new(1, stretch, 1)
				table.insert(kids, { part = c, rel = rel.Rotation + rel.Position * Vector3.new(1, stretch, 1) })
			end
		end
		p.Anchored = true
		p.Transparency = 0
		p.Size = limb.Size * Vector3.new(1, stretch, 1)
		p.Parent = m
		if o.character then
			for _, c in o.character:GetChildren() do
				if c:IsA("Shirt") or c:IsA("Pants") or c:IsA("BodyColors") or c:IsA("CharacterMesh") then
					c:Clone().Parent = m
					clothed = true
				end
			end
			Instance.new("Humanoid").Parent = m -- clothing only draws on a model with a Humanoid
		end
		return m, p, kids
	end

	local rows = {}
	for _, s in strips do
		local stretch = 1 + s.trail + s.lead
		for r = 1, ROWS do
			local f0, f1 = (r - 1) / ROWS, r / ROWS
			local w = 1 - SHARP * math.min(1, math.abs((f0 + f1) / 2 - s.tip) * 2) -- stepped taper toward the tip
			local clip = Instance.new("Frame")
			clip.BackgroundTransparency, clip.BorderSizePixel, clip.ClipsDescendants = 1, 0, true
			clip.Parent = fillLayer
			local vp = Instance.new("ViewportFrame")
			vp.BackgroundTransparency, vp.BorderSizePixel = 1, 0
			vp.Ambient, vp.LightColor = Color3.fromRGB(190, 192, 200), Color3.fromRGB(150, 150, 150)
			vp.LightDirection = -Lighting:GetSunDirection()
			local vcam = Instance.new("Camera")
			vcam.FieldOfView = 3
			vcam.Parent = vp
			vp.CurrentCamera = vcam
			local model, p, kids = copyOfLimb(stretch)
			model.Parent = vp
			vp.Parent = clip
			local k
			if ink > 0 then
				k = Instance.new("Frame")
				k.BackgroundColor3, k.BorderSizePixel = inkColor, 0
				k.Parent = inkLayer
			end
			table.insert(rows, { s = s, v0 = s.v0 + (s.v1 - s.v0) * f0, v1 = s.v0 + (s.v1 - s.v0) * f1, w = w, clip = clip, vp = vp, cam = vcam, part = p, kids = kids, ink = k })
		end
	end

	local hidden = o.hide
	if not hidden then
		hidden = { limb }
		for _, c in limb:GetDescendants() do
			if c:IsA("BasePart") then
				table.insert(hidden, c)
			end
		end
	end
	local was = {}

	local function layout()
		local cf = getCF()
		local a, b = cf * Vector3.new(0, half, 0), cf * Vector3.new(0, -half, 0)
		local look = cam.CFrame.LookVector
		local along = (b - a) - look * (b - a):Dot(look) -- the limb as the camera sees it
		local L = along.Magnitude
		if L < 0.05 then
			gui.Enabled = false -- pointing straight at the camera: nothing to streak
			return
		end
		gui.Enabled = true
		local X, Z = along.Unit, -look
		local Y = Z:Cross(X)
		local x0, x1 = -maxTrail * L - ink, L + maxLead * L + ink
		local y0, y1 = -width / 2 - ink, width / 2 + ink
		local W, H = x1 - x0, y1 - y0
		local shoulder = (a + b) / 2 - X * (L / 2)
		local centre = shoulder + X * ((x0 + x1) / 2)
		card.Size = Vector3.new(W, H, 0.05)
		card.CFrame = CFrame.fromMatrix(centre, X, Y, Z)
		local vcf = CFrame.fromMatrix(centre + Z * (H / 2 / math.tan(math.rad(1.5))), X, Y, Z)
		local hulls = coverHulls(o.cover, shoulder, X, Y)
		for _, r in rows do
			local s = r.s
			local xl, xr = -s.trail * L * r.w, L + s.lead * L * r.w
			local rw, rh = xr - xl, r.v1 - r.v0 + 0.012
			r.clip.Position = UDim2.fromScale((xl - x0) / W, (y1 - r.v1) / H)
			r.clip.Size = UDim2.fromScale(rw / W, rh / H)
			r.vp.Size = UDim2.fromScale(W / rw, H / rh)
			r.vp.Position = UDim2.fromScale(-(xl - x0) / rw, -(y1 - r.v1) / rh)
			r.cam.CFrame = vcf
			r.part.CFrame = cf * CFrame.new(0, (s.trail - s.lead) * half, 0)
			for _, kid in r.kids do
				kid.part.CFrame = r.part.CFrame * kid.rel
			end
			if r.ink then
				local il, ir = clipInk(hulls, xl - ink, xr + ink, (r.v0 + r.v1) / 2)
				r.ink.Visible = il ~= nil
				if il then
					r.ink.Position = UDim2.fromScale((il - x0) / W, (y1 - r.v1 - ink) / H)
					r.ink.Size = UDim2.fromScale((ir - il) / W, (rh + 2 * ink) / H)
				end
			end
		end
	end

	-- Built INVISIBLE and kept on the limb every frame, so it is already drawn when play() shows it. A GUI made
	-- on the marker itself first draws 1-3 render frames late: the limb was gone with nothing in its place.
	local function visible(on)
		for _, r in rows do
			r.vp.ImageTransparency = on and 0 or 1
			if r.ink then
				r.ink.BackgroundTransparency = on and 0 or 1
			end
		end
	end
	visible(false)
	layout()
	card.Parent = workspace.Terrain
	-- o.manual = true: nothing is laid out until arm() (a few frames before the hit), so several prepared streaks
	-- (one per limb) cost nothing while idle. Then show() on the frame and hide() after it: neither yields.
	local active = not o.manual
	local warm = RunService.RenderStepped:Connect(function()
		if active then
			layout()
		end
	end)
	local born = os.clock()

	local h = { rows = #rows, clothed = clothed }
	-- A manual streak's GUI is switched OFF while idle. With ~120 ViewportFrames alive at once (four idle streaks),
	-- the ghosts' pictures in SmearFX.stack came out faint and see-through; idle ones must not be drawn at all.
	if o.manual then
		gui.Enabled = false
	end
	function h.arm()
		active = true
		layout()
	end
	function h.show()
		active = true
		layout()
		visible(true)
		for _, p in hidden do
			if was[p] == nil then
				was[p] = p.Transparency
			end
			p.Transparency = 1
		end
	end
	function h.hide()
		for p, t in was do
			p.Transparency = t
		end
		table.clear(was)
		visible(false)
		active = not o.manual
		if o.manual then
			gui.Enabled = false
		end
	end
	function h.play() -- yields for the hold; returns { frames, seconds, rows, clothed }
		h.show()
		local t0, shown = os.clock(), 0
		repeat
			shown += 1
			RunService.RenderStepped:Wait()
		until os.clock() - t0 >= hold
		h.hide()
		return { frames = shown, seconds = os.clock() - t0, rows = #rows, clothed = clothed, warmed = t0 - born }
	end
	function h.destroy()
		warm:Disconnect()
		card:Destroy()
		gui:Destroy()
	end
	return h
end

-- One call, for when nothing was prepared: builds, waits 3 render frames for the GUI to draw, plays, cleans up.
-- The smear is then 3 frames late; prepare() at the wind-up and play() on the marker is the exact version.
function SmearFX.streak(o)
	local h = SmearFX.prepare(o)
	for _ = 1, 3 do
		RunService.RenderStepped:Wait()
	end
	local r = h.play()
	h.destroy()
	return r
end

-- =====================================================================================================
-- Teeth, ghosts and arcs (the run / pose-swap drawings). A ghost is a picture of the real limb (ViewportFrame);
-- its torn edges and the teeth are flat bars. All on a card turned in 3D so its X axis is the direction of motion.
-- The cards sit IN the world at the limb's depth (not always-on-top), so nearer body parts cover them.
-- =====================================================================================================

local function newCard()
	local card = Instance.new("Part")
	card.Name = "SmearCard"
	card.Anchored, card.CanCollide, card.CanQuery, card.CanTouch, card.CastShadow = true, false, false, false, false
	card.Transparency = 1
	card.Size = Vector3.new(1, 1, 0.05)
	local gui = Instance.new("SurfaceGui")
	gui.Face = Enum.NormalId.Back
	gui.LightInfluence = 0
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 120
	gui.ResetOnSpawn = false
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Adornee = card
	gui.Parent = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui")
	local inkLayer = Instance.new("Frame")
	inkLayer.BackgroundTransparency, inkLayer.Size, inkLayer.ZIndex = 1, UDim2.fromScale(1, 1), 1
	inkLayer.Parent = gui
	local fillLayer = inkLayer:Clone()
	fillLayer.ZIndex = 2
	fillLayer.Parent = gui
	return card, gui, inkLayer, fillLayer
end

local function cloneLimb(limb, character)
	local m = Instance.new("Model")
	local p = limb:Clone()
	local kids = {}
	for _, c in p:GetDescendants() do
		if c:IsA("JointInstance") or c:IsA("Constraint") or c:IsA("BaseScript") then
			c:Destroy()
		elseif c:IsA("BasePart") then
			c.Anchored = true
			table.insert(kids, { part = c, rel = limb.CFrame:ToObjectSpace(c.CFrame) })
		end
	end
	p.Anchored = true
	p.Transparency = 0
	p.Parent = m
	if character then
		for _, c in character:GetChildren() do
			if c:IsA("Shirt") or c:IsA("Pants") or c:IsA("BodyColors") or c:IsA("CharacterMesh") then
				c:Clone().Parent = m
			end
		end
		if m:FindFirstChildWhichIsA("Clothing") or m:FindFirstChildWhichIsA("CharacterMesh") then
			Instance.new("Humanoid").Parent = m -- clothing only draws on a model with a Humanoid
		end
	end
	return m, p, kids
end

-- One limb's drawing kit, built ahead of time and kept invisible until show(): ONE ViewportFrame holding a copy
-- of the real limb (for ghosts) plus a pool of flat bars (the torn teeth) and ink rows.
-- Why one viewport: Studio did not redraw ~100 small ViewportFrames changed in the same frame (they showed
-- empty, leaving only their ink: black slabs). One per ghost redraws on the frame.
-- o.limb, o.character, o.bars (pool, default 72), o.ink (studs, default 0.04), o.inkColor
function SmearFX.stack(o)
	local limb = o.limb
	local ink = o.ink or 0.04
	local inkColor = o.inkColor or Color3.fromRGB(22, 23, 33)
	local ROWS = 3
	local card, gui, inkLayer, fillLayer = newCard()
	local clip = Instance.new("Frame")
	clip.BackgroundTransparency, clip.BorderSizePixel, clip.ClipsDescendants = 1, 0, true
	clip.Parent = fillLayer
	local vp = Instance.new("ViewportFrame")
	vp.BackgroundTransparency, vp.BorderSizePixel, vp.ImageTransparency = 1, 0, 1
	vp.Ambient, vp.LightColor = Color3.fromRGB(190, 192, 200), Color3.fromRGB(150, 150, 150)
	vp.LightDirection = -Lighting:GetSunDirection()
	local vcam = Instance.new("Camera")
	vcam.FieldOfView = 3
	vcam.Parent = vp
	vp.CurrentCamera = vcam
	local model, copy, kids = cloneLimb(limb, o.character)
	model.Parent = vp
	vp.Parent = clip
	local bars, inks = {}, {}
	for _ = 1, o.bars or 72 do
		local f = Instance.new("Frame")
		f.BorderSizePixel, f.Visible = 0, false
		f.Parent = fillLayer
		local k = Instance.new("Frame")
		k.BackgroundColor3, k.BorderSizePixel, k.Visible = inkColor, 0, false
		k.Parent = inkLayer
		table.insert(bars, { fill = f, ink = k })
	end
	for _ = 1, 48 do
		local k = Instance.new("Frame")
		k.BackgroundColor3, k.BorderSizePixel, k.Visible = inkColor, 0, false
		k.Parent = inkLayer
		table.insert(inks, k)
	end
	card.Parent = workspace.Terrain

	local s = {}
	-- TIMING (measured by logging every engine step and tiling every recorded frame). With an Animator playing
	-- on its own, a new pose reaches the screen BEFORE anything a script does on the same step: a property
	-- change (Transparency, Visible, GUI layout) shows 1 render frame later, a part's CFrame 2 frames later, and
	-- the marker signal itself fires a step late. For a drawing that must sit on one exact animation frame,
	-- let the script own the clock: track:AdjustSpeed(0), and each render frame set track.TimePosition and call
	-- show() / hide the limbs together (see SmearRun.client.luau).
	-- q.cf     CFrame the limb is drawn at          q.dir    world direction of its motion
	-- q.mode   "teeth": the limb stays 3D; pointed bars stick out BEHIND its trailing edge
	--          "ghost": the limb is hidden; its picture is shown with torn bars on both edges
	-- q.y0, q.y1  part of the limb used, along its length, -1 (fist/foot) .. 1 (shoulder/hip)
	-- q.trail, q.lead  {min, max} studs a bar sticks out behind / ahead (below 0.02 = no bar)
	-- q.th     {min, max} strip thickness in studs      q.drop  chance a strip is left out     q.seed
	-- q.color  bar colour (default limb.Color); q.upperColor for bars beside the limb's upper half
	-- q.cover  parts the ink is cut over (see INK AND THE BODY)
	-- Returns the number of bars shown.
	function s.show(q)
		local cam = workspace.CurrentCamera
		local look = cam.CFrame.LookVector
		local d = q.dir - look * q.dir:Dot(look)
		local n, ni = 0, 0
		local ghost = q.mode == "ghost"
		if d.Magnitude > 1e-3 then
			local rng = Random.new(q.seed or 1)
			local X, Z = d.Unit, -look
			local Y = Z:Cross(X)
			local cf, hs = q.cf, limb.Size / 2
			local c = cf.Position
			local pts = {}
			for sx = -1, 1, 2 do
				for sz = -1, 1, 2 do
					for _, fy in { q.y0 or -1, q.y1 or 1 } do
						local w = cf * Vector3.new(sx * hs.X, fy * hs.Y, sz * hs.Z) - c
						table.insert(pts, { w:Dot(X), w:Dot(Y) })
					end
				end
			end
			local H = hull(pts)
			local lo, hi, ulo, uhi = math.huge, -math.huge, math.huge, -math.huge
			for _, p in H do
				lo, hi, ulo, uhi = math.min(lo, p[2]), math.max(hi, p[2]), math.min(ulo, p[1]), math.max(uhi, p[1])
			end
			local trail, lead = q.trail or { 0, 0 }, q.lead or { 0, 0 }
			local M = math.max(trail[2], lead[2], 0) + 0.1
			local x0, x1, y0, y1 = ulo - M - ink, uhi + M + ink, lo - ink, hi + ink
			local W, Hh = x1 - x0, y1 - y0
			local centre = c + X * ((x0 + x1) / 2) + Y * ((y0 + y1) / 2)
			card.Size = Vector3.new(W, Hh, 0.05)
			card.CFrame = CFrame.fromMatrix(centre, X, Y, Z)
			if ghost then -- the limb's picture, cut to the part of its length that is used
				clip.Position, clip.Size = UDim2.fromScale(0, (y1 - hi) / Hh), UDim2.fromScale(1, (hi - lo) / Hh)
				vp.Size, vp.Position = UDim2.fromScale(1, Hh / (hi - lo)), UDim2.fromScale(0, -(y1 - hi) / (hi - lo))
				vcam.CFrame = CFrame.fromMatrix(centre + Z * (Hh / 2 / math.tan(math.rad(1.5))), X, Y, Z)
				copy.CFrame = cf
				for _, kid in kids do
					kid.part.CFrame = cf * kid.rel
				end
			end
			local hulls = coverHulls(q.cover, c, X, Y)
			local function bar(xl, xr, vb, vt, inkL, inkR)
				n += 1
				local b = bars[n]
				if not b then
					return
				end
				local colour = q.color or limb.Color
				if q.upperColor and cf:PointToObjectSpace(c + X * ((xl + xr) / 2) + Y * ((vb + vt) / 2)).Y > 0 then
					colour = q.upperColor
				end
				b.fill.BackgroundColor3 = colour
				b.fill.Position = UDim2.fromScale((xl - x0) / W, (y1 - vt) / Hh)
				b.fill.Size = UDim2.fromScale((xr - xl) / W, (vt - vb + 0.012) / Hh)
				local il, ir = clipInk(hulls, xl - inkL, xr + inkR, (vb + vt) / 2)
				if il then
					b.ink.Position = UDim2.fromScale((il - x0) / W, (y1 - vt - ink) / Hh)
					b.ink.Size = UDim2.fromScale((ir - il) / W, (vt - vb + 2 * ink) / Hh)
				end
				b.fill.Visible, b.ink.Visible = true, ink > 0 and il ~= nil
			end
			local v = lo
			while v < hi - 0.02 do
				local v1 = math.min(v + rng:NextNumber(q.th[1], q.th[2]), hi)
				local T, L = rng:NextNumber(trail[1], trail[2]), rng:NextNumber(lead[1], lead[2])
				local tip, keep = rng:NextNumber(0.25, 0.75), rng:NextNumber() >= (q.drop or 0)
				for r = 1, ROWS do
					local f0, f1 = (r - 1) / ROWS, r / ROWS
					local ra, rb = v + (v1 - v) * f0, v + (v1 - v) * f1
					local a, b = interval(H, (ra + rb) / 2)
					if a then
						local w = math.max(0, 1 - math.abs((f0 + f1) / 2 - tip) * 2.2) -- pointed: full length at the tip row
						if ghost then
							ni += 1
							local k = inks[ni]
							if k and ink > 0 then -- ink round the limb's picture
								local il, ir = clipInk(hulls, a - ink, b + ink, (ra + rb) / 2)
								k.Visible = il ~= nil
								if il then
									k.Position = UDim2.fromScale((il - x0) / W, (y1 - rb - ink) / Hh)
									k.Size = UDim2.fromScale((ir - il) / W, (rb - ra + 2 * ink) / Hh)
								end
							end
							if keep and T * w > 0.02 then
								bar(a - T * w, a + 0.03, ra, rb, ink, 0)
							end
							if keep and L * w > 0.02 then
								bar(b - 0.03, b + L * w, ra, rb, 0, ink)
							end
						elseif keep and T * w > 0.02 then
							bar(a - T * w, a + 0.06, ra, rb, ink, 0)
						end
					end
				end
				v = v1
			end
		end
		vp.ImageTransparency = (ghost and d.Magnitude > 1e-3) and 0 or 1
		for i = n + 1, #bars do
			bars[i].fill.Visible, bars[i].ink.Visible = false, false
		end
		for i = ni + 1, #inks do
			inks[i].Visible = false
		end
		return n
	end
	function s.clear()
		vp.ImageTransparency = 1
		for _, b in bars do
			b.fill.Visible, b.ink.Visible = false, false
		end
		for _, k in inks do
			k.Visible = false
		end
	end
	function s.destroy()
		card:Destroy()
		gui:Destroy()
	end
	return s
end

-- Thin pointed arcs along measured paths (a foot, a hand). Flat colour with ink, on camera-facing cards in the world.
-- o.count arcs available (default 6), o.ink, o.inkColor
function SmearFX.arcs(o)
	o = o or {}
	local ink = o.ink or 0.04
	local inkColor = o.inkColor or Color3.fromRGB(22, 23, 33)
	local SEG, PPS = 14, 120
	local set = {}
	for _ = 1, o.count or 6 do
		local card, gui, inkLayer, fillLayer = newCard()
		local segs = {}
		for _ = 1, SEG do
			local f = Instance.new("Frame")
			f.BorderSizePixel, f.AnchorPoint, f.Visible = 0, Vector2.new(0.5, 0.5), false
			f.Parent = fillLayer
			local k = f:Clone()
			k.BackgroundColor3 = inkColor
			k.Parent = inkLayer
			table.insert(segs, { fill = f, ink = k })
		end
		card.Parent = workspace.Terrain
		table.insert(set, { card = card, gui = gui, segs = segs })
	end

	local s = {}
	-- list of { points = {Vector3, ...} (the path, in order), width (studs), color, s0, s1 (part of the path, 0..1),
	--           ext (overshoot), side (1 or -1: which way it bulges) }
	function s.show(list, cover) -- cover: parts the ink is cut over (see INK AND THE BODY)
		local cam = workspace.CurrentCamera
		local Xc, Yc, Zc = cam.CFrame.RightVector, cam.CFrame.UpVector, -cam.CFrame.LookVector
		for n, arc in set do
			local a = list[n]
			local P = a and a.points
			local on = P ~= nil and (P[#P] - P[1]).Magnitude > 0.3
			if on then
				local mid = P[math.ceil(#P / 2)]
				local function uv(p)
					local w = p - mid
					return Vector2.new(w:Dot(Xc), w:Dot(Yc))
				end
				local p0, pm, p2 = uv(P[1]), Vector2.zero, uv(P[#P])
				local ctrl = pm * 2 - (p0 + p2) / 2
				local function at(t)
					return p0 * ((1 - t) ^ 2) + ctrl * (2 * t * (1 - t)) + p2 * (t ^ 2)
				end
				local hulls = coverHulls(cover, mid, Xc, Yc)
				local t0, t1 = (a.s0 or 0) - (a.ext or 0.15), (a.s1 or 1) + (a.ext or 0.15)
				local R = (p2 - p0).Magnitude * (1.2 + 2 * (a.ext or 0.15)) + 1
				arc.card.Size = Vector3.new(2 * R, 2 * R, 0.05)
				arc.card.CFrame = CFrame.fromMatrix(mid, Xc, Yc, Zc)
				for j, seg in arc.segs do
					local ta, tb = t0 + (t1 - t0) * (j - 1) / SEG, t0 + (t1 - t0) * j / SEG
					local pa, pb = at(ta), at(tb)
					local dir = pb - pa
					local len = dir.Magnitude
					local w = a.width * math.sin(math.pi * (j - 0.5) / SEG) ^ 0.75
					local nrm = Vector2.new(-dir.Y, dir.X) / math.max(len, 1e-6)
					local pc = (pa + pb) / 2 + nrm * ((a.side or 1) * w * 0.41)
					local pos = UDim2.fromOffset((pc.X + R) * PPS, (R - pc.Y) * PPS)
					local rot = math.deg(math.atan2(-dir.Y, dir.X))
					seg.fill.Position, seg.fill.Rotation = pos, rot
					seg.fill.Size = UDim2.fromOffset(len * 1.25 * PPS, math.max(w * 1.18, 0.012) * PPS)
					seg.fill.BackgroundColor3 = a.color
					seg.ink.Position, seg.ink.Rotation = pos, rot
					seg.ink.Size = UDim2.fromOffset((len * 1.25 + ink) * PPS, (math.max(w * 1.18, 0.012) + 2 * ink) * PPS)
					local inked = ink > 0
					for _, h in hulls do
						local ha, hb = interval(h, pc.Y)
						if ha and pc.X >= ha and pc.X <= hb then
							inked = false
						end
					end
					seg.fill.Visible, seg.ink.Visible = true, inked
				end
			else
				for _, seg in arc.segs do
					seg.fill.Visible, seg.ink.Visible = false, false
				end
			end
		end
	end
	function s.clear()
		s.show({})
	end
	function s.destroy()
		for _, arc in set do
			arc.card:Destroy()
			arc.gui:Destroy()
		end
	end
	return s
end

return SmearFX
