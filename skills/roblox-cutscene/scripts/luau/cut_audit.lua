-- Cut-continuity audit (run after preview.lua + _G.CSR()). For every cut it finds the SUBJECT (the
-- visible actor nearest the outgoing shot's look point), then measures, from the last frame of the
-- outgoing shot to the first frame of the incoming one:
--   jump  - how far the subject's screen position moves (screen widths; collocation / eye trace)
--   flip  - whether its on-screen direction of travel reverses (screen direction)
--   size  - how much its on-screen height changes (x times; jump cuts are small changes)
-- Returns one line per cut plus a summary. Screen coords: x -1 (left) .. +1 (right), y -1 .. +1 (up).
local p = _G.CS
local shots = p.data.camera
local vs = workspace.CurrentCamera.ViewportSize
local ASPECT = vs.Y > 1 and vs.X / vs.Y or 16 / 9      -- the aspect the engine frames for

local function screen(t, pos)
	p:evaluate(t)
	local cf, fov = p.cameraCFrame, p.cameraFov
	local d = cf:PointToObjectSpace(pos)
	if d.Z >= -0.1 then return nil end
	local th = math.tan(math.rad(fov) / 2)
	return Vector2.new((d.X / -d.Z) / (th * ASPECT), (d.Y / -d.Z) / th), 5 / (-d.Z * th)
end

-- the anchor: the visible actor part (Torso or head) nearest a shot's look point
local function nearest(t)
	p:evaluate(t)
	local look, best, ba, bd = p.cameraLook, nil, nil, math.huge
	for name, a in pairs(p.actors) do
		if not a.hidden then
			for _, nm in ipairs({ "Torso", "hhead", "Head" }) do
				local part = a.model:FindFirstChild(nm)
				if part and (part.Position - look).Magnitude < bd then best, ba, bd = part, name, (part.Position - look).Magnitude end
			end
		end
	end
	return best, ba
end
local function inFrame(t, pos)
	local sp = screen(t, pos)
	return sp and math.abs(sp.X) <= 1 and math.abs(sp.Y) <= 1
end
-- the part a viewer's eye follows across the cut: chosen by the INCOMING framing; on the outgoing
-- side the same part of the outgoing subject (same actor -> literally the same part). If that part
-- is out of the outgoing frame, the part the outgoing shot was framed on (both sides); if the
-- subject is not in the outgoing frame at all, the eye is on the outgoing LOOK point (partA nil).
local function subjectAt(T)
	local pn, an = nearest(T)
	local po, ao = nearest(T - 0.02)
	if not pn or not po then return nil end
	local same = (ao == an)
	local first = same and pn or (p.actors[ao].model:FindFirstChild(pn.Name) or po)
	if inFrame(T - 0.02, first.Position) then return an, first, pn end
	if inFrame(T - 0.02, po.Position) then
		return an, po, same and po or (p.actors[an].model:FindFirstChild(po.Name) or pn)
	end
	return an, nil, pn
end

local lines, jumps, flips, nw = {}, {}, 0, {}
local function whipAt(T)
	for _, w in ipairs(p.data.whips or {}) do if math.abs(w.t - T) < 1e-3 then return true end end
	return false
end
for i = 2, #shots do
	local T = shots[i].t0
	local whip = whipAt(T)
	local name, partA, partB = subjectAt(T)
	if name then
		p:evaluate(T - 0.02); local posA = partA and partA.Position or p.cameraLook
		local sa, ha = screen(T - 0.02, posA)
		p:evaluate(T); local posB = partB.Position
		local sb, hb = screen(T, posB)
		-- on-screen direction of travel either side of the cut
		p:evaluate(T - 0.12); local a0 = partA and partA.Position or p.cameraLook
		local s0 = screen(T - 0.12, a0)
		p:evaluate(T + 0.1); local b1 = partB.Position
		local s1 = screen(T + 0.1, b1)
		local line
		if sa and sb then
			local jump = (sb - sa).Magnitude / 2           -- in screen widths
			local flip = false
			if s0 and s1 then
				local va, vb = sa.X - s0.X, s1.X - sb.X
				if math.abs(va) > 0.04 and math.abs(vb) > 0.04 and (va > 0) ~= (vb > 0) then flip = true; flips += 1 end
			end
			table.insert(jumps, jump)
			if not whip then table.insert(nw, jump) end
			line = string.format("%5.2f %-22s->%-22s %-8s jump %.2f%s size x%.1f", T, shots[i - 1].name, shots[i].name, name .. "." .. partB.Name .. (partA and "" or "<-look"), jump,
				flip and " FLIP" or "", hb / ha) .. (whip and " WHIP" or "")
		else
			line = string.format("%5.2f %-22s->%-22s %-8s (off screen on one side)", T, shots[i - 1].name, shots[i].name, name)
		end
		table.insert(lines, line)
	end
end
table.sort(jumps)
local n = #jumps
local sum = 0
for _, j in ipairs(jumps) do sum += j end
table.insert(lines, string.format("SUMMARY: %d cuts measured, mean jump %.2f screen widths, median %.2f, worst %.2f, direction flips %d",
	n, sum / n, jumps[math.max(1, n // 2)], jumps[n], flips))
table.sort(nw)
local ns = 0
for _, j in ipairs(nw) do ns += j end
table.insert(lines, string.format("NON-WHIP CUTS: %d, mean jump %.3f, median %.3f, worst %.2f", #nw, ns / #nw, nw[math.max(1, #nw // 2)], nw[#nw]))
return table.concat(lines, "\n")
