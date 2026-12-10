-- Treadmill comparison: our run loop next to reference R6 runs, alternating a front and a side
-- camera every 6 s. Expects ReplicatedStorage._R6Show with Rig, RunLoop_Ours (E.bakeRange(comp,
-- "RunLoop_Ours", 0, 0.6, 60, true)) and Refs/<KeyframeSequences> cloned from Creator Store packs
-- (scripts deleted first). Rigs sit on a diagonal so neither camera overlaps them. Billboard labels
-- do NOT show in the Studio MCP video capture: ours is the first in the list (nearest, left).
local RS = game:GetService("RunService")
local KSP = game:GetService("KeyframeSequenceProvider")
local f = game.ReplicatedStorage:WaitForChild("_R6Show")
local list = {
	{ f:WaitForChild("RunLoop_Ours"), "OURS" },
	{ f.Refs:WaitForChild("RefRun1"), "Ref run 1" }, -- name your own reference clips (scripts deleted) RefRun1, RefRun2
	{ f.Refs:WaitForChild("RefRun2"), "Ref run 2" },
}
local X0, GAP = 300, 7
for i, item in list do
	local rig = f.Rig:Clone()
	rig.HumanoidRootPart.Anchored = true
	rig:PivotTo(CFrame.new(X0 + (i - 2) * GAP, 3, (i - 2) * GAP))
	rig.Parent = workspace
	local bb = Instance.new("BillboardGui"); bb.Size = UDim2.fromOffset(200, 30); bb.StudsOffset = Vector3.new(0, 3.2, 0); bb.AlwaysOnTop = true; bb.Adornee = rig.Head; bb.Parent = rig.Head
	local l = Instance.new("TextLabel"); l.Size = UDim2.fromScale(1, 1); l.BackgroundTransparency = 1; l.Text = item[2]; l.TextColor3 = Color3.new(1, 1, 1); l.TextStrokeTransparency = 0; l.TextSize = 20; l.Font = Enum.Font.GothamBold; l.Parent = bb
	local hum = rig:FindFirstChildOfClass("Humanoid")
	local an = hum:FindFirstChildOfClass("Animator") or Instance.new("Animator", hum)
	local a = Instance.new("Animation"); a.AnimationId = KSP:RegisterKeyframeSequence(item[1])
	local tr = an:LoadAnimation(a); tr.Looped = true; tr.Priority = Enum.AnimationPriority.Action4; tr:Play(0)
end
local cam = workspace.CurrentCamera
local t0 = os.clock()
RS.RenderStepped:Connect(function()
	cam.CameraType = Enum.CameraType.Scriptable
	cam.FieldOfView = 30
	local t = os.clock() - t0
	if t % 12 < 6 then
		cam.CFrame = CFrame.lookAt(Vector3.new(X0 - 8, 4.5, -44), Vector3.new(X0, 2.4, 0))
	else
		cam.CFrame = CFrame.lookAt(Vector3.new(X0 - 44, 3.5, 0), Vector3.new(X0, 2.4, 0))
	end
end)
