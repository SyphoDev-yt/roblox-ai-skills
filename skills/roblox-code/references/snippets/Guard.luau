--!strict
-- Guard - a service loop that survives its own errors. Measured 2026-10-31: a prop that fell out of the world
-- threw inside DisasterService's tick, and the bare while-loop died with it, so no disaster worked for the rest
-- of the session while everything else looked alive. One bad tick must cost one tick.

local Guard = {}

function Guard.loop(name: string, seconds: number, body: () -> ())
	task.spawn(function()
		while true do
			local ok, err = xpcall(body, debug.traceback)
			if not ok then
				warn(`[{name}] tick failed: {err}`)
			end
			task.wait(seconds)
		end
	end)
end

return Guard
