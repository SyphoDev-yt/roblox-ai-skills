--!strict
-- TutorialClient - shows a contextual tutorial card when the server sends one.
-- (roblox-liveops template, stage 2. The card is a roblox-ui spec shipped as
-- <Screen>.model.json; this binds to it BY NAME:
--   TutorialTitle (label), TutorialBody (label), TutorialOkButton (button).
-- A missing name warns once and that part fails inert.)
--
-- The server already decided this is the one tutorial for now (once each, a
-- gap between them, none during onboarding), so the client only shows it: the
-- card stays up for Liveops.Tutorials.cardSeconds or until OK is pressed. It is
-- an overlay, not a page, so it never closes what the player has open.
--
--   TutorialClient.start({ remote = Net.client("Tutorial") })
--
-- `holdWhile` (optional) delays the card while it returns true, and the card's
-- time starts when it shows. Pass the battle screen's state: the server ends a
-- battle (and may send a card) a beat before the client closes the battle
-- screen, so without it the card lands on the win/lose screen (measured
-- 2026-10-15 in a pilot game: card 1.5 s before the panel closed).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Liveops = require(ReplicatedStorage.Shared.Config.Liveops)

local T = Liveops.Tutorials
local TutorialClient = {}

local function find(root: Instance, name: string): any
	local inst = root:FindFirstChild(name, true)
	if not inst then
		warn(`[Liveops] {root.Name} has no '{name}'`)
	end
	return inst
end

function TutorialClient.start(opts: {
	remote: RemoteEvent?,
	show: ((ScreenGui) -> ())?,
	hide: ((ScreenGui) -> ())?,
	holdWhile: (() -> boolean)?,
})
	if not T.enabled or not opts.remote then
		return
	end
	local remote = opts.remote :: RemoteEvent
	local gui =
		Players.LocalPlayer:WaitForChild("PlayerGui"):WaitForChild(T.screen, 15) :: ScreenGui?
	if not gui then
		warn(`[Liveops] no {T.screen} screen in PlayerGui`)
		return
	end
	local screen = gui :: ScreenGui
	local title = find(screen, "TutorialTitle") :: TextLabel?
	local body = find(screen, "TutorialBody") :: TextLabel?
	local ok = find(screen, "TutorialOkButton") :: GuiButton?
	local token = 0
	local arrived = 0 -- counts cards received, so a held card knows if a newer one came

	local function hide()
		token += 1
		if opts.hide then
			opts.hide(screen)
		else
			screen.Enabled = false
		end
	end
	if ok then
		ok.Activated:Connect(hide)
	end
	remote.OnClientEvent:Connect(function(msg: any)
		if type(msg) ~= "table" then
			return
		end
		arrived += 1
		local nth = arrived
		local hold = opts.holdWhile
		if hold then
			local waited = 0
			while hold() and waited < 120 do
				waited += task.wait(0.2)
			end
			if arrived ~= nth then
				return -- a newer card arrived while this one waited
			end
		end
		if title then
			title.Text = tostring(msg.title or "")
		end
		if body then
			body.Text = tostring(msg.body or "")
		end
		token += 1
		local mine = token
		if opts.show then
			opts.show(screen)
		else
			screen.Enabled = true
		end
		task.delay(T.cardSeconds, function()
			if token == mine then
				hide()
			end
		end)
	end)
end

return TutorialClient
