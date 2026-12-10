--[[
prompt_reach.luau - every ProximityPrompt must be reachable by a player standing
on the floor beside the thing it is attached to.

Run it through Studio MCP `execute_luau` (datamodel_type "Server" during a
playtest, so runtime-created prompts exist), after setting FLOOR_Y. Returns
{ prompts = n, unreachable = { "<path> needs X > max" } }. An empty list is a
PASS; `prompts = 0` is a FAIL (a verifier must find its own target).

WHY (2026-10-07, a creature game, section 2): a "Return Seeds" prompt was
parented to a big tree's trunk. A prompt measures its range from its PARENT's
position, and the trunk's centre is 20 studs up, so a player hugging the trunk
was 19 studs away from a 12-stud prompt - unreachable forever, with every gate
green. Proven to FAIL: a prompt on the trunk centre reports "needs 17.9 > 12";
moved to an attachment 3 studs above the floor it needs 5.5 and passes.

The test geometry: a standing HumanoidRootPart is ~3 studs above the floor, and
the closest a player can stand is the parent part's half-width plus 1.5 studs.
]]

local FLOOR_Y = 8 -- set to the game's floor height
local STAND_HEIGHT = 3

local bad, n = {}, 0
for _, d in workspace:GetDescendants() do
	if d:IsA("ProximityPrompt") then
		n += 1
		local par = d.Parent
		local pos, body
		if par:IsA("Attachment") then
			pos, body = par.WorldPosition, par.Parent
		elseif par:IsA("BasePart") then
			pos, body = par.Position, par
		elseif par:IsA("Model") then
			pos, body = par:GetPivot().Position, nil
		end
		if pos then
			local half = if body and body:IsA("BasePart") then math.max(body.Size.X, body.Size.Z) / 2 else 0
			local need = math.sqrt((pos.Y - (FLOOR_Y + STAND_HEIGHT)) ^ 2 + (half + 1.5) ^ 2)
			if need > d.MaxActivationDistance then
				table.insert(bad, `{d:GetFullName()} needs {string.format("%.1f", need)} > {d.MaxActivationDistance}`)
			end
		end
	end
end
if n == 0 then
	return { prompts = 0, unreachable = { "FAIL: no ProximityPrompts found - run during a playtest" } }
end
return { prompts = n, unreachable = bad }
