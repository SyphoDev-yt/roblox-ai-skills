-- Studio test only: builds the first player's own avatar as an anchored R6 rig for SmearTest ("avatar" mode).
local Players = game:GetService("Players")
local folder = Instance.new("Folder")
folder.Name = "_SmearRigs"
folder.Parent = workspace
local function build(plr)
	if folder:FindFirstChild("Avatar") then
		return
	end
	local ok, rig = pcall(function()
		local desc = Players:GetHumanoidDescriptionFromUserId(plr.UserId)
		return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R6)
	end)
	if not ok then
		workspace:SetAttribute("SmearRigError", tostring(rig))
		return
	end
	rig.Name = "Avatar"
	rig.HumanoidRootPart.Anchored = true
	rig:PivotTo(CFrame.new(40, 403, 0))
	rig.Parent = folder
end
Players.PlayerAdded:Connect(build)
for _, p in Players:GetPlayers() do
	build(p)
end
