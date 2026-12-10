# DataStores

Read this for any save or load code, and when saves load twice, lose data, duplicate items
after a teleport, or throw "too many requests".

Every DataStore call is a network request from the server. It can fail, it can be throttled,
and it can race another server writing the same key. Data-loss bugs share the shape of every
trap in `traps.md`: **nothing errors, and the wrong snapshot quietly wins.**

---

## Where it lives

```
src/server/Services/DataService.luau   the ONLY file that touches DataStoreService
src/shared/Config/DataConfig.luau      store name, autosave seconds, lease seconds, retries, schema
src/shared/Core/SaveData.luau          defaults, migrate, sanitize - pure, spec'd
src/shared/Core/SessionLock.luau       the UpdateAsync check-and-set - pure, spec'd
```

Other services never call DataStoreService. They get the loaded profile table from
DataService through Knit (`Knit.GetService("DataService"):GetProfile(player)`) and change it
in memory. DataService decides when it is written. Two systems writing one key is the most
common cause of rollbacks, so **search for `DataStoreService`, `GetDataStore` and any profile
library before writing new code.** If the project already uses one (ProfileStore, for
example), extend it. Do not add a second writer.

---

## The rules

1. **Key by UserId**, never by name: `"Player_" .. player.UserId`. Names change.
2. **`pcall` every call.** A failed load is a network failure, not a new player. Mark the
   session as not loaded and refuse to save it, or the defaults overwrite real progress on the
   next autosave. Gate saves on "load succeeded", not on "load did not fail".
3. **Load on `PlayerAdded`, save on `PlayerRemoving`, in `game:BindToClose`, and on an autosave
   timer** (60-120 s, in Config). Never save on every value change.
4. **Write with `UpdateAsync` plus a session lock.** Every `SetAsync` on a player key needs a
   written reason in a comment.
5. **The `UpdateAsync` callback is pure.** It cannot yield, Roblox may run it more than once,
   and returning `nil` cancels the write. Granting items, firing remotes or incrementing a
   counter inside it can happen twice. Act after the call returns.
6. **Read everything you save before the first yield in `PlayerRemoving`.** The Player is
   torn down soon after leave. (The source states that since 2026-11-11 the server destroys the
   Player 5 seconds after the handlers run. Not re-verified here; the rule holds either way.)
7. **Only JSON-like data persists**: numbers, strings, booleans, and tables with string keys or
   sequential number keys. Convert `Vector3`, `CFrame`, `Color3` and Instances to plain tables.
   NaN and infinity do not survive a round trip: sanitize before save (see
   `simulator-economy.md`).
8. **Players already in the server when `KnitStart` runs** never fire `PlayerAdded` for you.
   Loop `Players:GetPlayers()` once after connecting.

---

## Session locking

A player can be in two servers for a moment: a teleport, a fast rejoin, a crashed server that
has not let go. Both load, both later save, and the last blind write wins. A session lock makes
one server the owner of a key at a time.

`UpdateAsync` is the right primitive because its callback sees the current value, so the
check-and-set is atomic per request. Write the decision as a pure Core module, so every branch
is a Lune spec and the callback is one line:

```lua
--!strict
-- src/shared/Core/SessionLock.luau
local SessionLock = {}

export type Lock = { owner: string, at: number }
export type Record = { data: any?, lock: Lock? }

--- Returns the record to write, or nil to cancel because another live server holds it.
function SessionLock.claim(record: Record?, sessionId: string, now: number, lease: number): Record?
	local out: Record = if record then table.clone(record) else {}
	local lock = out.lock
	if lock and lock.owner ~= sessionId and now - lock.at < lease then
		return nil
	end
	out.lock = { owner = sessionId, at = now }
	return out
end

--- Saves only while this session owns the key. release = true clears the lock in the
--- same write (the final save on leave). nil = ownership lost, never write the snapshot.
function SessionLock.save(record: Record?, sessionId: string, now: number, data: any, release: boolean): Record?
	if not record or not record.lock or record.lock.owner ~= sessionId then
		return nil
	end
	return { data = data, lock = if release then nil else { owner = sessionId, at = now } }
end

return SessionLock
```

The specs worth having (all five pass under the scaffold's `lune run test`, checked
2026-12-01):

- a new player's empty key can be claimed;
- a live lease held by another server blocks the claim;
- an expired lease can be taken, and the data comes with it;
- a server that lost the lock cannot write its stale snapshot;
- the final save releases the lock in the same write.

Numbers:

- **Lease** at least 3x the autosave interval: 60 s autosave, 300 s lease. Each autosave
  refreshes it. A longer lease protects more but locks a player out for longer after a crash.
- **Session id** from `HttpService:GenerateGUID(false)`, not `game.JobId`, which is `""` in
  Studio.
- **Claim blocked:** retry 3 times with backoff (about 2, 4, 8 s), then kick with a plain
  message ("Your data is still saving in another server. Rejoin in a minute.") or load
  read-only. Never load defaults and carry on.

The record at the key is `{ data = ..., lock = ... }`. Keys saved earlier as plain data need a
one-time migration on first claim. Decide that rule in `SaveData.migrate` and spec it; do not
guess the shape at runtime.

---

## DataService shape

```lua
--!strict
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Knit = require(ReplicatedStorage.Packages.Knit)
local Config = require(ReplicatedStorage.Shared.Config.DataConfig)
local SessionLock = require(ReplicatedStorage.Shared.Core.SessionLock)
local SaveData = require(ReplicatedStorage.Shared.Core.SaveData)

local SESSION_ID = HttpService:GenerateGUID(false)

local DataService = Knit.CreateService({
	Name = "DataService",
	_profiles = {} :: { [Player]: { [string]: any } },
})

function DataService:KnitInit()
	self._store = DataStoreService:GetDataStore(Config.StoreName)
end

function DataService:_save(player: Player, release: boolean)
	local profile = self._profiles[player] -- nil when the load failed: never save defaults
	if not profile then
		return
	end
	local data = SaveData.serialize(profile) -- read BEFORE any yield
	local ok, err = pcall(function()
		self._store:UpdateAsync(`Player_{player.UserId}`, function(record)
			return SessionLock.save(record, SESSION_ID, os.time(), data, release)
		end)
	end)
	if not ok then
		warn(`[DataService] save failed for {player.UserId}: {err}`)
	end
end
```

`KnitStart` connects `PlayerAdded` (claim, then `SaveData.migrate` and `SaveData.sanitize`, then
`self._profiles[player] = ...`), `PlayerRemoving` (`_save(player, true)`, then clear the entry),
the autosave on `Guard.loop("DataService", Config.AutosaveSeconds, ...)`, and `BindToClose`:

```lua
game:BindToClose(function()
	local pending = 0
	for _, player in Players:GetPlayers() do
		pending += 1
		task.spawn(function()
			self:_save(player, true)
			pending -= 1
		end)
	end
	while pending > 0 do
		task.wait()
	end -- the server gives every BindToClose handler 30 s in total
end)
```

Saves run in parallel because 30 s is shared by everyone in the server.

---

## Retry and backoff

```lua
local function withRetry<T>(fn: () -> T, attempts: number): (boolean, T?)
	for i = 1, attempts do
		local ok, result = pcall(fn)
		if ok then
			return true, result
		end
		if i < attempts then
			task.wait(2 ^ i + math.random()) -- jitter, so servers do not retry in step
		end
	end
	return false, nil
end
```

- **Retry only what is safe to repeat.** A full-state `UpdateAsync` is safe to re-run.
  `IncrementAsync` is not: a failed call may still have been applied, and a retry adds twice.
- **A failed write does not prove the write did not happen.** When it matters, confirm with an
  uncached read first (`DataStoreGetOptions` with `UseCache = false`; it costs a real request).
- **Inside `BindToClose` there is no time for long backoff.** Cap the attempts so the last one
  starts well inside the 30 s.

---

## Budgets and limits

Read the live budget instead of trusting a table:
`DataStoreService:GetRequestBudgetForRequestType(Enum.DataStoreRequestType.UpdateAsync)`.

| Limit | Value | Confidence |
|---|---|---|
| Value size per key | 4,194,304 characters | docs |
| Key, store and scope names | 50 characters | docs |
| `GetAsync` cache after a read | about 4 s (a re-read right after a write can be stale) | docs |
| `BindToClose` total | 30 s | docs |
| Throttled requests | queue, then fail with errors 301-306 | docs |
| Per-key throughput | about 25 MB/min read, 4 MB/min write | source, not re-verified |
| Request budget | since 2026-07-29, one per-experience budget shared with Open Cloud: 300/min plus a per-CCU amount (reads 40, writes 20, lists 2). `UpdateAsync` spends both read and write. Per-server limits still apply. | source, not re-verified |
| Storage | 500 MB + 1 MB per lifetime user, on the compressed latest version of each key | source, not re-verified |

Error names say which budget ran out: `...ExperienceThrottled` is the shared experience
budget, `...GameServerThrottled` is this server's limit or a full queue. A hot shared key can
throttle on its own (`KeyThrottled`) while the budget has room.

The design rules do not change with the numbers: coalesce changes, save on a timer and on
leave, and never write per change.

---

## OrderedDataStore leaderboards

Only for numeric rankings. Values must be **integers**. No versioning and no metadata
(`DataStoreKeyInfo` is nil).

```lua
local board = DataStoreService:GetOrderedDataStore(Config.LeaderboardStore)
local ok, pages = pcall(function()
	return board:GetSortedAsync(false, 50) -- false = descending; page size 1-100
end)
if ok then
	for rank, entry in pages:GetCurrentPage() do
		-- entry.key, entry.value
	end
end
```

- Write the board on the autosave timer, not on every change.
- Refresh the displayed board on a server timer (60 s is plenty) and send it to clients through
  one `Net` remote. Never page the store per viewer.
- `AdvanceToNextPageAsync` yields; wrap a paging loop in `pcall`.
- A balance past `2^53` (about `9e15`) is not an exact integer. Rank by a log or a capped value.
- The source mentions `BatchGetAsync(keys)` on ordered stores, reading up to 100 keys in one
  request. Not re-verified here; check the API page before using it.

---

## Versioning, metadata and migration

- Store a `schema` number with the data. On load, if `data.schema < Config.Schema`, migrate
  forward in `SaveData.migrate`, a pure function with a spec per old version.
- `ListVersionsAsync` and `GetVersionAsync` recover a key after a bad write. The source also
  names `GetVersionAtTimeAsync(key, unixMillis)`; check it exists before relying on it.
- **Metadata and UserIds are cleared on any write that does not supply them again.** In
  `UpdateAsync` the callback gets `(value, keyInfo)` and can return
  `(newValue, keyInfo:GetUserIds(), keyInfo:GetMetadata())` to keep them.
- Pass the player's UserId on writes. It is what Right to be Forgotten tooling matches on.

---

## Right to be Forgotten and Open Cloud

You must delete a user's data on request. Keep the UserId in a static key pattern
(`Player_{UserId}`) so tooling can find every key. The source says automated RTBF deletion
templates were in beta during 2026 (Creator Hub data stores manager); check the current state.
Keep a list of every store a player touches.

Open Cloud reads and writes the same stores from outside the game with scoped API keys. Useful
for admin tools and migrations. The key is a secret: never in `src/shared/`, which replicates to
every client.

Temporary cross-server state (matchmaking queues, per-round data) belongs in
`MemoryStoreService`, not DataStores.

---

## Testing it

- **The gates cover the logic.** `SessionLock`, `SaveData.migrate` and `SaveData.sanitize` are
  pure, so a corrupt save, an old schema and a stolen lock are all Lune specs.
- **Studio writes live data.** Use a separate test experience, with Game Settings > Security >
  *Enable Studio Access to API Services* on. Without it, requests fail.
- **Log every load and save** with a tagged line (`[DataService] loaded 1234 schema 3 coins 500`)
  and read it back with `get_console_output`. `execute_luau` on the Server DataModel DOES reach the
  running game (measured 2026-10-07, built-in MCP; the old "edit DataModel only" was the retired
  third-party server), so reading a player's live attributes there works. Calling the DataStore
  itself from that context is untested: treat it as a probe, not as the check.
- **A human runs the round trip**: join, change a value, leave, rejoin, report the value and any
  Output warnings. The two-server cases (teleport, rapid rejoin) need a published place or a
  multi-client test; Studio's single Run mode cannot produce them. Studio Run mode also has its
  own lower request limits, so throttling is not tested there.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| Progress reset to zero | failed load treated as a new player, then saved | refuse to save an unloaded session |
| Items duplicate after a teleport | two servers, blind `SetAsync` | `UpdateAsync` + session lock |
| Old progress comes back | stale server saved over newer data | lock check inside the callback |
| Granted twice | side effect inside the `UpdateAsync` callback | act after the call returns |
| Lost on shutdown | no `BindToClose` save | parallel saves in `BindToClose` |
| 301-306 errors, "too many requests" | saving per change | coalesce; timer + leave |
| Read right after a write is old | `GetAsync` cache | `UseCache = false` when it matters |
| Save fails or loads garbage | NaN, infinity, Vector3 or an Instance in the data | sanitize and serialize first |
| Profile empty for early joiners | `PlayerAdded` connected after they joined | loop `GetPlayers()` once |

Where this differs from the source: Instances stay in the Service, rules move into Core with
specs, autosave runs on `Guard.loop`, and testing follows roblox-code's play-mode rules.

Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), roblox-datastores, 2026-12-01.
