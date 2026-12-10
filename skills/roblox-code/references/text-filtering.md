# Text filtering and chat

Read this before showing any text a player typed to another player: pet names, plot or shop
signs, nametags, guild names, notes, board posts, trade messages. And before touching chat.

Roblox's text-filtering page is blunt about the stakes: if a game is detected showing unfiltered
text, "the system removes the game until you add filtering". Nothing errors before that happens.

---

## Which call for which text

| Text | Who sees it | Do |
|---|---|---|
| Player-to-player chat (anything that lets players talk back and forth in under 60 s) | others | **TextChatService.** It filters per receiver. Never a custom remote-and-label chat |
| A new sign, pet name, plot name, nametag | everyone | `TextFilter.submit(author, slot, raw)` -> `GetNonChatStringForBroadcastAsync` |
| The same text loaded from a save | everyone | `TextFilter.broadcast(author, raw)`, every load |
| A note or name only one player sees | that player | `TextFilter.forViewer(author, raw, viewer)` -> `GetNonChatStringForUserAsync` |
| Text the player only sees themselves while typing | the typer | nothing; never filter per keystroke |
| Your own static text (UI labels, quest names) | everyone | nothing (guidelines: static developer text needs no filtering) |
| Random words or generated codes, text from a web API | others | filter it like player text (the docs list both) |

`GetChatForUserAsync` is deprecated and returns `""`. Chat goes through TextChatService.

---

## Where it lives

```
src/server/Modules/TextFilter.luau    the only caller of TextService  <- snippets/TextFilter.luau
src/shared/Config/TextConfig.luau     length, rate limit, cache, placeholder (below)
```

A server **ModuleScript**, not a `.server.luau` Script: every service that labels something
requires it, and a Script cannot be required. It sits under `ServerScriptService` because
`FilterStringAsync` is server-only and nothing about it should replicate. Require it from a Knit
service with `require(ServerScriptService.Server.Modules.TextFilter)`. Copy it unchanged: it
passes all seven gates in a fresh scaffold (checked 2026-12-02), wired into a service as a sign
setter. It has no spec: everything in it either calls `TextService` or is a few lines of
bookkeeping around it.

```lua
--!strict
-- src/shared/Config/TextConfig.luau (Shared, so a TextBox can show the same MaxLength)
return {
	MaxLength = 30, -- characters (utf8), after trimming
	MaxBytes = 200, -- raw payload cap, checked before any string work
	MinSecondsBetweenEdits = 60, -- chat guidelines: at least one minute per player per editable text
	CacheSeconds = 300, -- one filter result reused for the same author + text
	CachePerAuthor = 20, -- distinct texts cached per author before that cache is cleared
	Placeholder = "...", -- shown when filtering failed
}
```

---

## The rules

1. **Filter on the server, once per submission.** The docs: "called once each time a user submits
   a message". The client sends the raw text as a request; the server cleans it (type, byte cap,
   control characters, trim, utf8 length), rate-limits it, filters it, and only then sets the
   label, attribute or replicated value.
2. **Fail closed.** The docs: "If it fails, do not display the text to any user." Every
   `TextFilter` call returns nil on failure; show `TextConfig.Placeholder` or the old value, never
   the raw text.
3. **Never retry `FilterStringAsync` by hand.** The docs say it retries internally.
4. **The author must be in this server.** It "currently throws if `fromUserId` is not online on the
   current server". A sign whose author left keeps the broadcast string it already has; that is
   what the broadcast form is for (docs: a sign that stays after its author leaves).
5. **Store the RAW text, keyed by UserId, and filter again on every load.** The filter and the
   viewers change; a filtered string saved last month is not a filtered string today. Keying by
   UserId keeps it deletable for Right to Erasure (`datastores.md`).
6. **Rate-limit every editable public text to one submit per minute per player.** This is in
   Roblox's chat guidelines (signs, pet and plate renames, posts). `TextFilter.submit` enforces it
   per slot, and keeps the clock for one window after a player leaves so a rejoin to the same server
   does not skip it. A move to another server does reset it; that is acceptable.
7. **Every call yields.** After it returns, check the thing you are labelling still exists and still
   belongs to the author. `submit` already drops a result superseded by a newer submit to the same
   slot (`nil, "superseded"`), so a slow filter cannot paint an old name over a new one.
8. **`####` is a valid result.** Broadcast filtering is strict and can hash ordinary words. Size
   the label for it, and where the name does not need to be free text, let players pick from a list
   you control instead.
9. **Cache, bounded.** One filter result per (author, text) for `CacheSeconds`, at most
   `CachePerAuthor` texts per author, dropped when the author leaves. A player renaming in a loop
   costs one cache, not server memory.

A sign setter, the whole edge:

```lua
Net.server("SetSign").OnServerEvent:Connect(function(player: Player, raw: unknown)
	local plot = self._plots[player] -- ownership before anything else
	if not plot then
		return
	end
	local shown, why = TextFilter.submit(player, "PlotSign", raw)
	if not shown then
		if why == "filter failed" then
			plot.Sign.Text = TextConfig.Placeholder
		end
		return -- rate limited, too long, superseded, author left: leave the sign as it was
	end
	if plot.Parent and self._plots[player] == plot then -- still here after the yield
		plot.Sign.Text = shown
		self._raw[player].PlotSign = TextFilter.clean(raw) -- the unfiltered text is what gets saved
	end
end)
```

---

## TextChatService

- **All player-to-player chat goes through it.** The guidelines define chat as "any feature that
  lets players hold a back-and-forth conversation in under 60 seconds", and say Roblox "might take
  your game down" if players can converse outside it. A radio, phone or DM feature is chat.
- It filters automatically, per receiver, from each player's account settings.
- **Custom channels** (team, party, proximity) are created on the server. Who receives a message is
  decided by `TextChannel.ShouldDeliverCallback`, which "should be defined on the server only".
- **Formatting** is client-side: `TextChatService.OnIncomingMessage` / `OnChatWindowAdded` /
  `OnBubbleAdded` return properties (prefix, colour, bubble style). The sources say these callbacks
  and `ShouldDeliverCallback` must not yield; cache anything they need first.
- **Commands:** a `TextChatCommand` with `PrimaryAlias`. `Triggered` hands over the UNFILTERED
  text: authorise on the server, and never show that text to anyone.
- **System messages:** `TextChannel:DisplaySystemMessage(text)` is local to one client. Use it for
  your own text only; player text in a system message still needs `TextFilter`.
- **Can these players chat at all?** `TextChatService:CanUsersChatAsync` (server) before offering a
  chat button between two players; it yields and errors if a user left.
- **Platform-integrated chat.** The docs: with it enabled, "custom chat must use Roblox's native
  systems". The guidelines set May 2027 for preset phrases to go through Quick Words. The sources
  add that platform-integrated chat becomes required for all games in May 2027 and that message
  text then becomes unreadable from code (`Text` returns `""`, `OnIncomingMessage` stops firing).
  **Not verified on a Roblox page here.** Either way: build new chat features on `TextChatCommand`
  and system messages, not on reading or rewriting message text. Signs, boards and pet names are
  not chat and are unaffected.

---

## Testing it

- **Gates:** rojo build, luau-lsp and selene prove the module's requires and API names. They do
  not prove that filtering happens.
- **Studio:** how strictly Studio filters is not documented and was not measured here. Do not
  judge the filter in Studio.
- **Published test place, two accounts:** set a sign to a test word that should hash, read it from
  the second account. Rename twice inside a minute: the second must log `rate limited`. Leave
  while a sign is up: it must stay.
- Log failures only (`[TextFilter] filter failed for <userId>`); never log the raw text of other
  players at volume.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| Game removed for unfiltered text | a label shows raw player text | every path through `TextFilter` |
| Raw text appeared once | filter error shown the raw string | fail closed |
| Old name overwrote a new one | slow filter finished last | `submit` supersedes by slot |
| Sign blank after author left | re-filtered after they left (throws) | keep the broadcast string |
| Name fine yesterday, hashed today | correct: filter changed | filter on every load |
| Server memory grows with renames | unbounded cache | `CachePerAuthor` |
| Chat works in Studio, game limited live | custom chat outside TextChatService | TextChatService |

Facts checked against create.roblox.com TextService, TextFilterResult, ui/text-filtering,
chat/in-experience-text-chat and chat/guidelines, 2026-12-02. Adapted from EL4CTEO/roblox-skills
roblox-text-chat (MIT) and TabooHarmony/roblox-brain roblox-text (MIT), 2026-12-02.
