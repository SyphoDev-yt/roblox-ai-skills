# Teleports and matchmaking

Read this for anything that moves players between places or servers: lobby -> round server,
party teleports, return-to-lobby, a matchmaking queue, or when players get stuck on "teleporting",
arrive alone, arrive with duplicated items, or a match starts one player short.

---

## Two facts that changed (2026-12-02, docs)

- **`ReserveServer` / `ReserveServerAsync` are deprecated** ("no longer supported"), and so are
  `TeleportOptions.ShouldReserveServer` and `ReservedServerAccessCode`. The replacement: put a GUID
  from `HttpService:GenerateGUID(false)` in `TeleportOptions.ReservedServerId`. "The first teleport
  using some new ID creates the reserved server. Reusing the same ID routes subsequent teleports
  to that same reserved server." So the match id IS the server id; no access code to store.
- **Teleports can be tested in Studio.** `TeleportAsync` works in Test and Team Test: "the
  destination place opens as a new test server". Limits: only `TeleportAsync` (not `Teleport`,
  `TeleportPartyAsync`, `TeleportToPlaceAsync`), only places in the same experience, `JobId` and
  `PrivateServerId` are empty in Test, VIP-server teleports fail, and Team Test may hand back a
  different `PrivateServerId`, so always re-use your own `ReservedServerId`. Older advice says
  teleports do not work in Studio; that is out of date.

---

## Where it lives

```
src/shared/Core/Matchmaking.luau        form matches + teleport retry policy, pure <- snippets/Matchmaking.luau
tests/Matchmaking.spec.luau             8 specs                                     <- snippets/Matchmaking.spec.luau
src/shared/Config/MatchConfig.luau      every name, timeout and window               (below)
src/server/Services/MatchService.luau   lobby: queue, match, assign, teleport        <- snippets/MatchService.luau
src/server/Services/RoundService.luau   round place: roster check, arrival wait      (below)
```

`Matchmaking`, `MatchService` and the `RoundService` excerpt below pass all seven gates in a fresh
scaffold, with no advisory type errors of their own (checked 2026-12-02; add `"JoinQueue"` to
`Net.luau` first). The spec bites:
a subset-sum loop run in the wrong direction fails two specs. **Only the gates have run.** No
MemoryStore request and no teleport has been made by this code.

```lua
--!strict
-- src/shared/Config/MatchConfig.luau. Names carry a version: change the ticket shape, bump the
-- name, so old tickets still in the live queue are never read as new ones.
return {
	RoundPlaceId = 0, -- a place in THIS experience
	QueueName = "MatchQueue_v1",
	AssignmentMap = "MatchAssign_v1",
	InvisibleSeconds = 30, -- a read batch is hidden from other servers this long
	TicketSeconds = 300, -- a ticket nobody matched expires
	AssignmentSeconds = 120, -- an assignment nobody picked up expires
	RosterSeconds = 3600, -- the round server reads its roster within this
	PollSeconds = 3, -- lobby checks its own tickets for an assignment
	MatchEverySeconds = 2,
	Match = { MatchSize = 4, BaseWindow = 100, WindowGrowthPerSecond = 10, MaxWindow = 500 },
	Retry = { MaxAttempts = 4, BaseDelay = 1, MaxDelay = 8, FloodDelay = 15 },
}
```

---

## Start simple: one lobby server

If the lobby holds enough players to fill a round on its own, **skip MemoryStore**. Keep the queue
in a server table, run `Matchmaking.form` on it, and teleport each match with one `TeleportAsync`
and a fresh `ReservedServerId`. Cross-server matchmaking is for when a single lobby server cannot
fill rounds fast enough. It costs MemoryStore budget, more moving parts, and failure cases that
only show up live.

---

## Lobby -> round server

```lua
local options = Instance.new("TeleportOptions")
options.ReservedServerId = HttpService:GenerateGUID(false) -- the match id; reuse it for latecomers
options:SetTeleportData({ matchId = options.ReservedServerId })
TeleportService:TeleportAsync(Config.RoundPlaceId, partyPlayers, options) -- pcall'd, see Retries
```

- **Server only, at most 50 players per call, one experience.** All players passed must be in the
  calling server. Larger groups: split the call, same `ReservedServerId`.
- **Only one routing field per `TeleportOptions`** (`ReservedServerId`, `ServerInstanceId`,
  `VipServerId`, `ForcePublicServer`, ...). Setting two errors.
- **A party is one ticket and one call.** Every member must be in the same lobby server (form the
  party there). `TeleportInitFailed` still fires once per player, so a party can partly fail;
  retrying each player with the same options sends them to the same server.
- **"Success is not arrival"** (nonlooped). `TeleportAsync` returning means accepted. The round
  server decides what to do with who actually turned up.

### Teleport data is a hint, never a fact

The docs: "Exploiters can spoof teleport data", and it is "visible to the client and
unencrypted". So it carries an id, nothing that has value. The round server reads
`player:GetJoinData().TeleportData`, takes the `matchId` as a string, and checks the **roster the
lobby wrote to MemoryStore** before trusting anything. A spoofed id fails, because it has to name a
real match that lists that user. Currency, items and loadouts come from the player's DataStore
profile, never from teleport data.

```lua
-- RoundService (round place). The roster, not the teleport data, decides who belongs here.
local assignments = MemoryStoreService:GetHashMap(Config.AssignmentMap)
local roster: { number }? = nil

local function belongs(player: Player): boolean
	local data: any = player:GetJoinData().TeleportData -- untrusted shape
	local matchId = if type(data) == "table" and type(data.matchId) == "string"
		then data.matchId
		else nil
	if not matchId then
		return false
	end
	if not roster then
		local ok, found = pcall(function()
			return assignments:GetAsync(`roster:{matchId}`)
		end)
		if not ok or type(found) ~= "table" or type(found.userIds) ~= "table" then
			return false
		end
		roster = found.userIds
	end
	return table.find(roster :: { number }, player.UserId) ~= nil
end
```

A player who does not belong goes back to the lobby (`TeleportAsync(LobbyPlaceId, { player })`),
not kicked: a bad lookup must not cost a real player their match. Wait for the roster to arrive up
to a timeout (`ArrivalSeconds`, 20-30 s), then start with whoever came, or send everyone back if
too few did.

### Saving across the hop

The DataStore session lock (`datastores.md`) is what stops duplicated items here. The lobby's
`PlayerRemoving` save releases the lock when the player leaves for the round; the round server's
claim may find it still held for a moment and must retry with backoff (2, 4, 8 s) before giving
up. Save on the lobby **before** calling `TeleportAsync` for anything earned in the lobby, and
never move inventory through teleport data.

---

## Retries

Two separate failures, both handled:

1. `TeleportAsync` **throws** (pcall it): retry like `Failure`.
2. It returns, and then **`TeleportInitFailed(player, result, message, placeId, options)`** fires
   on the server: the player stayed. Pass the same `options` back to `TeleportAsync` to retry.

`Matchmaking.retryDelay(result.Name, attempt, Config.Retry)` decides, following Roblox's own
SafeTeleport sample (retry `Flooded` after 15 s and `Failure` after a short wait, nothing else),
with the attempt cap the source lacked: an uncapped handler retries forever.

| Result | Retry? | Why |
|---|---|---|
| `Failure`, thrown error | yes, 1, 2, 4 s, up to `MaxAttempts` | transient; reserved servers especially |
| `Flooded` | yes, after 15 s | too many requests; retrying sooner floods more |
| `IsTeleporting` | no | one is already in flight |
| `GameFull`, `GameEnded`, `GameNotFound`, `Unauthorized` | no | the same request fails the same way: re-queue the player instead |

Give up visibly: tell the player and offer the queue again. Rate-limit the queue remote per player;
every teleport can cost DataStore writes on both ends.

---

## Matchmaking across lobby servers (MemoryStore)

`MatchService` is the whole lobby side. The design, and why:

1. **Queue a ticket**, one per party: `{ id, userIds, rating, joinedAt }`, with
   `queue:AddAsync(ticket, TicketSeconds)`. The lobby remembers its own tickets.
2. **Any lobby server forms matches.** `queue:ReadAsync(100, false, 0)` returns up to 100 items and
   hides them from every other server for `InvisibleSeconds`. So two servers never get the same
   ticket at once, and no lock is needed. `Matchmaking.form` matches them: parties never split,
   oldest first, a rating window that widens with waiting time.
3. **Hand out assignments, don't teleport.** `TeleportAsync` can only move players in the calling
   server, and the matched players are spread over many lobbies. The matcher writes
   `roster:<matchId>` and one `<ticketId> -> { matchId }` entry per ticket to a MemoryStore hash map.
4. **Put leftovers back, then remove the batch.** Unmatched tickets are re-added unchanged (their
   `joinedAt` keeps the widening) at priority 1, ahead of new tickets at 0. Then
   `RemoveAsync(batchId)`. If the server dies before that, the batch reappears after the timeout.
5. **Each lobby polls only its own tickets** (`PollSeconds`) and teleports the members it holds,
   with `ReservedServerId = matchId`.

Failure cases this accepts, on purpose: a player who leaves after queueing still gets matched, so a
round can start one short (the round server copes); a matcher that crashes after writing some
assignments makes a batch reappear and match again (an assignment for a ticket that is gone is
ignored). Both cost a short round, never an item.

**MemoryStore numbers** (docs, 2026-12-02): memory quota `64 KB + 1.2 KB x users` for the whole
experience; requests `1000 + 120 x concurrent users` per minute; items up to 32 KB; expiry at most
45 days (3,888,000 s); `ReadAsync` count at most 100; invisibility default 30 s. Polling one
ticket every 3 s is 20 requests a minute per queued party. Studio and live data are **isolated**,
so a Studio test never sees the live queue. Every call can fail: pcall, back off, and set the
shortest expiry that works.

Roblox also has its own **server matchmaking** (choosing which public server a joining player
lands in). It is a different feature from a lobby queue and was not checked here.

---

## Testing it

- **Gates:** `Matchmaking.spec` covers party splitting, oldest-first, the widening window, nobody
  in two matches, oversize parties and the retry table.
- **Studio Test / Team Test:** a lobby -> round teleport works and opens the round place as a new
  test server. Use it to check the roster check and the arrival wait. MemoryStore there is the
  Studio copy, empty of live tickets.
- **Published test place, 2+ accounts (only here):** cross-lobby matching, a party arriving
  together, a forced failure (wrong `RoundPlaceId`) giving up after `MaxAttempts`, items not
  duplicated across the hop.
- Log one line per step with the match id: `[MatchService] match <id> 4 players`, `[RoundService]
  <userId> belongs to <id>`. The two ends are different servers; the id is how you join the logs.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| Party split across two servers | a new `ReservedServerId` per player or per retry | one id per match, reused |
| Stuck on "teleporting", nothing happens | `TeleportInitFailed` not handled | retry with the same options |
| Retries forever | uncapped handler | `retryDelay` cap |
| Items duplicated after a round | blind save on one end, or items in teleport data | session lock; profile only |
| Round starts one short | a queued player left | accepted; arrival wait + fill or return |
| Same player in two matches | matching outside a single `ReadAsync` batch | match only inside a batch |
| Exploiter joins a round with gear | teleport data trusted | roster check, profile only |
| `ReserveServer` errors or warns | deprecated | `ReservedServerId` GUID |

Where this differs from the sources: retry decisions and match forming are a pure Core module
with specs, the retry is capped, assignments go through a hash map instead of teleporting from the
matcher, and reserved servers use `ReservedServerId` per the current docs.

Facts checked against create.roblox.com TeleportService, TeleportOptions, projects/teleport,
MemoryStoreQueue and cloud-services/memory-stores, 2026-12-02. Adapted from nonlooped/roblox-suite
roblox-teleport (MIT) and EL4CTEO/roblox-skills roblox-teleport-matchmaking (MIT), 2026-12-02.
