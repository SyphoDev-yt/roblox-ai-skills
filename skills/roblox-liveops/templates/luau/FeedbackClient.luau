--!strict
-- FeedbackClient - opens the feedback screen at the mailbox and sends the note.
-- (roblox-liveops template. The screen is a roblox-ui spec - type "input" for
-- the note box - shipped as <Screen>.model.json; this binds to it BY NAME:
--   NoteBox (TextBox), SendButton, CharCount (label), FeedbackStatus (label).
-- A missing name warns once and that part fails inert.)
--
-- The ProximityPrompt fires Triggered on the client too, so opening the screen
-- needs no round trip. Sending does: the server cleans, filters, rate-limits
-- and stores, and answers { ok, msg }.
--
--   FeedbackClient.start({ remote = Net.client("Feedback"), open = function(gui) UiController:Open(gui) end })

local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Liveops = require(ReplicatedStorage.Shared.Config.Liveops)

local F = Liveops.Feedback
local FeedbackClient = {}

local function find(root: Instance, name: string): any
	local inst = root:FindFirstChild(name, true)
	if not inst then
		warn(`[Liveops] {root.Name} has no '{name}'`)
	end
	return inst
end

function FeedbackClient.start(opts: {
	remote: RemoteEvent?,
	open: ((ScreenGui) -> ())?,
	close: ((ScreenGui) -> ())?,
})
	if not F.enabled or not opts.remote then
		return
	end
	local remote = opts.remote :: RemoteEvent
	local gui =
		Players.LocalPlayer:WaitForChild("PlayerGui"):WaitForChild(F.screen, 15) :: ScreenGui?
	if not gui then
		warn(`[Liveops] no {F.screen} screen in PlayerGui`)
		return
	end
	local screen = gui :: ScreenGui
	local box = find(screen, "NoteBox") :: TextBox?
	local send = find(screen, "SendButton") :: GuiButton?
	local count = find(screen, "CharCount") :: TextLabel?
	local status = find(screen, "FeedbackStatus") :: TextLabel?
	local sending = false

	local function show(msg: string)
		if status then
			status.Text = msg
		end
	end
	local function refreshCount()
		if box and count then
			count.Text = `{utf8.len(box.Text) or #box.Text}/{F.maxChars}`
		end
	end
	local function open()
		show(F.promptHint)
		if box then
			box.Text = ""
		end
		refreshCount()
		if opts.open then
			opts.open(screen)
		else
			screen.Enabled = true
		end
		if box then
			box:CaptureFocus()
		end
	end
	local function close()
		if opts.close then
			opts.close(screen)
		else
			screen.Enabled = false
		end
	end

	ProximityPromptService.PromptTriggered:Connect(function(prompt: ProximityPrompt, who: Player)
		if who == Players.LocalPlayer and prompt:IsDescendantOf(workspace) then
			local model = prompt:FindFirstAncestorWhichIsA("Model")
			if model and model.Name == F.mailboxName then
				open()
			end
		end
	end)
	if box then
		box:GetPropertyChangedSignal("Text"):Connect(function()
			local b = box :: TextBox
			if (utf8.len(b.Text) or #b.Text) > F.maxChars then
				b.Text = string.sub(b.Text, 1, utf8.offset(b.Text, F.maxChars + 1) - 1)
			end
			refreshCount()
		end)
	end
	if send then
		send.Activated:Connect(function()
			if sending or not box then
				return
			end
			sending = true
			show("Sending...")
			remote:FireServer((box :: TextBox).Text)
		end)
	end
	remote.OnClientEvent:Connect(function(reply: any)
		sending = false
		if type(reply) ~= "table" then
			return
		end
		show(tostring(reply.msg))
		if reply.ok then
			task.delay(1.6, close)
		end
	end)
end

return FeedbackClient
