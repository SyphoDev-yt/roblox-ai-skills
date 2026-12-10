--!strict
-- PhysicsMeter - Studio only. Times the physics step directly (PreSimulation to PostSimulation), because Studio's
-- FPS is capped by whatever else the machine is doing and hides the physics cost. Set workspace attribute
-- RDMeasure to a number of seconds from the server; each side writes RDResult<Side>.

local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")

local PhysicsMeter = {}

function PhysicsMeter.start(side: string)
	if not RunService:IsStudio() then
		return
	end
	local total, count, worst, t0 = 0, 0, 0, 0
	RunService.PreSimulation:Connect(function()
		t0 = os.clock()
	end)
	RunService.PostSimulation:Connect(function()
		local d = os.clock() - t0
		total += d
		count += 1
		worst = math.max(worst, d)
	end)
	workspace:GetAttributeChangedSignal("RDMeasure"):Connect(function()
		local seconds = workspace:GetAttribute("RDMeasure") :: number?
		if not seconds or seconds <= 0 then
			return
		end
		total, count, worst = 0, 0, 0
		local contacts, moving, send, recv, n = 0, 0, 0, 0, 0
		local stop = os.clock() + seconds
		while os.clock() < stop do
			RunService.Heartbeat:Wait()
			n += 1
			contacts += Stats.ContactsCount
			moving += Stats.MovingPrimitivesCount
			send += Stats.PhysicsSendKbps
			recv += Stats.PhysicsReceiveKbps
		end
		workspace:SetAttribute(
			`RDResult{side}`,
			string.format(
				"%s physAvg %.2f ms, worst %.1f ms, contacts %.0f, moving %.0f, physSend %.0f kbps, physRecv %.0f kbps, frames %d",
				side,
				total / math.max(count, 1) * 1000,
				worst * 1000,
				contacts / n,
				moving / n,
				send / n,
				recv / n,
				n
			)
		)
	end)
end

return PhysicsMeter
