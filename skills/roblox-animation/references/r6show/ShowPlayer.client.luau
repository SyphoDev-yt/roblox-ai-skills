-- Studio playtest player for a baked R6 clip (no upload). Expects ReplicatedStorage._R6Show with:
--   Showcase (ModuleScript: clip table with .duration and .root(t) -> CFrame travel),
--   R6Showcase (KeyframeSequence from Engine.bake), Rig (plain grey R6 from
--   Players:CreateHumanoidModelFromDescription(desc, R6), scripts/clothing/accessories removed).
-- Plays at 1.0x then 0.4x forever, side camera from the character's left, 75 ms hit-stop on "Hit".
local RS = game:GetService("RunService")
local f = game.ReplicatedStorage:WaitForChild("_R6Show")
local S = require(f:WaitForChild("Showcase"))
local ks = f:WaitForChild("R6Showcase")
local id = game:GetService("KeyframeSequenceProvider"):RegisterKeyframeSequence(ks)
local rig = f:WaitForChild("Rig"):Clone()
local BASE = CFrame.new(200, 3, 20)
rig.HumanoidRootPart.Anchored = true
rig:PivotTo(BASE)
rig.Parent = workspace
local hum = rig:FindFirstChildOfClass("Humanoid")
local animator = hum:FindFirstChildOfClass("Animator") or Instance.new("Animator", hum)
local anim = Instance.new("Animation"); anim.AnimationId = id
local track = animator:LoadAnimation(anim)
track.Priority = Enum.AnimationPriority.Action4
local gui = Instance.new("ScreenGui"); gui.Name = "R6ShowGui"; gui.Parent = game.Players.LocalPlayer:WaitForChild("PlayerGui")
local lbl = Instance.new("TextLabel"); lbl.Size = UDim2.fromOffset(160, 40); lbl.Position = UDim2.fromOffset(20, 20)
lbl.BackgroundTransparency = 1; lbl.TextColor3 = Color3.new(1, 1, 1); lbl.TextStrokeTransparency = 0; lbl.TextSize = 28; lbl.Font = Enum.Font.GothamBold; lbl.Parent = gui
local cam = workspace.CurrentCamera
local speed = 1
local stopping = false
track:GetMarkerReachedSignal("Hit"):Connect(function()
	if stopping then return end
	stopping = true
	track:AdjustSpeed(0)
	task.wait(0.075 / speed)
	track:AdjustSpeed(speed)
	stopping = false
end)
local camZ = BASE.Position.Z
RS.RenderStepped:Connect(function(dt)
	local t = track.IsPlaying and track.TimePosition or 0
	local cf = BASE * S.root(t)
	rig.HumanoidRootPart.CFrame = cf
	camZ += (cf.Position.Z - 6 - camZ) * math.min(1, dt * 6)
	cam.CameraType = Enum.CameraType.Scriptable
	cam.FieldOfView = 50
	cam.CFrame = CFrame.lookAt(Vector3.new(BASE.Position.X - 20, 4.5, camZ), Vector3.new(BASE.Position.X, 3.2, camZ))
end)
task.wait(6) -- the MCP video capture starts a few seconds into the playtest
while true do
	for _, sp in { 1, 0.4 } do
		speed = sp
		lbl.Text = sp == 1 and "1.0x" or "0.4x"
		track:Play(0, 1, sp)
		task.wait(S.duration / sp + 0.4)
		track:Stop(0)
		task.wait(0.8)
	end
end
