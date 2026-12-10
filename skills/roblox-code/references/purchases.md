# Purchases: developer products and game passes

Read this before writing any code that sells something for Robux: developer products (coins,
boosts, revives), game passes (VIP, 2x coins), or the shop UI that prompts them.

A receipt handler fails in two directions and both cost real money or real trust: it **grants
twice** (the player gets 2,000 coins for 1,000, and a dupe spreads) or it **takes the Robux and
grants nothing** (a support ticket, a refund, a review). Neither one errors.

**After writing or changing the handler, run Roblox's `rbx-process-receipt-misuse` skill over it**
(Studio MCP: `list_roblox_skills` -> `get_roblox_skill`). It audits double grants, granting before
saving, missing `NotProcessedYet` on failure and out-of-experience purchases. A finding is fixed
before the game ships. That audit is the checker for this file; the gates below cannot see a
receipt run.

---

## Where it lives

```
src/server/Purchases.server.luau      the ONE ProcessReceipt + pass ownership <- snippets/Purchases.server.luau
src/shared/Core/ReceiptLedger.luau    grant-exactly-once decision, pure       <- snippets/ReceiptLedger.luau
tests/ReceiptLedger.spec.luau         9 specs                                  <- snippets/ReceiptLedger.spec.luau
src/shared/Config/StoreConfig.luau    every product id, pass id and limit      (below)
src/server/Services/DataService.luau  GetProfile + SaveNow                     (datastores.md, below)
```

Copy the three snippets unchanged. They pass all seven gates in a fresh scaffold, luau-lsp
included, with no advisory type errors of their own (checked 2026-12-02). The spec bites:
making a failed save return Granted fails two of the nine specs.

`Purchases.server.luau` is a **Script**, not a Knit service, on purpose: `ProcessReceipt` must be
set once, by one server Script, and set at once. A place with no callback auto-acknowledges
receipts, and an acknowledged receipt can never be fetched again. So the Script assigns the
callback at the top level, before anything yields, and the callback itself waits for Knit.

```lua
--!strict
-- src/shared/Config/StoreConfig.luau. Ids are public (the client prompts with them), so Shared.
export type Product = { Id: number, Grant: string, Currency: string?, Amount: number? }

return {
	Products = {
		Coins100 = { Id = 0, Grant = "Currency", Currency = "Coins", Amount = 100 },
		Coins1000 = { Id = 0, Grant = "Currency", Currency = "Coins", Amount = 1000 },
	} :: { [string]: Product },
	Passes = { VIP = 0, DoubleCoins = 0 } :: { [string]: number }, -- game pass ids, NOT asset ids
	ReceiptHistory = 100, -- newest PurchaseIds kept in each profile
	WaitForDataSeconds = 30, -- how long a receipt waits on join for the profile to load
}
```

Id `0` is a placeholder and is logged at boot. A duplicate id is logged too.

---

## The receipt rule, step by step

`ReceiptLedger.process` is the whole decision. The Script only gathers its inputs.

1. **Player not in this server -> `NotProcessedYet`.** Roblox delivers it again when they join.
2. **Wait for the profile** (up to `WaitForDataSeconds`, while the player stays). Pending receipts
   are delivered on JOIN, usually before the data has loaded, and `ProcessReceipt` has **no
   time-based retry**: `NotProcessedYet` there means "not until the next purchase or rejoin". A
   handler that gives up instantly on join strands every pending purchase.
3. **No profile -> `NotProcessedYet`.** This is also the two-server case: the docs say the same
   purchase can run on two servers at once when the player joins a second server before the
   first callback returns. With the session lock (datastores.md) only one server holds a loaded
   profile; the other one waits and declines.
4. **PurchaseId already in the profile's ledger -> do not grant.** Go to step 6.
5. **Grant, then record the PurchaseId, with no yield between.** The product's handler comes from
   a table keyed by product id, built from `StoreConfig`. No handler, a handler that throws, or
   one that returns false -> `NotProcessedYet` and nothing is recorded.
6. **Save now, under the session lock.**
7. **`PurchaseGranted` only if that save landed.** Otherwise `NotProcessedYet`. The grant and the
   id stay in memory together, so the redelivery, or the next autosave, can never grant twice.

Why the ledger is not optional: the docs list a `PurchaseGranted` that "can still fail to record on
the backend". Roblox then delivers the same receipt again. Without the id in the saved profile, that
second delivery grants a second time. Roblox's own sample calls this "one unavoidable scenario that
leads to duplicate granting"; the ledger saved in the same write as the grant closes it.

**Cap by count, never by age.** `ReceiptHistory = 100` keeps the newest 100 ids (about 6 KB).
Unresolved purchases "are not removed or refunded after the escrow period expires", so a very old
receipt can still come back.

---

## What DataService must provide

The Script calls two methods. Both fit the `DataService` shape in `datastores.md`:

```lua
function DataService:GetProfile(player: Player): { [string]: any }?
	return self._profiles[player] -- set only after the claim AND migrate succeeded
end

-- _save that reports whether the write landed. The flag is set by the LAST callback run, because
-- UpdateAsync may run the callback more than once; nil from SessionLock.save cancels the write.
function DataService:SaveNow(player: Player): boolean
	local profile = self._profiles[player]
	if not profile then
		return false
	end
	local data = SaveData.serialize(profile)
	local wrote = false
	local ok, err = pcall(function()
		self._store:UpdateAsync(`Player_{player.UserId}`, function(record)
			local out = SessionLock.save(record, SESSION_ID, os.time(), data, false)
			wrote = out ~= nil
			return out
		end)
	end)
	if not ok then
		warn(`[DataService] SaveNow failed for {player.UserId}: {err}`)
	end
	return ok and wrote
end
```

`SaveData.serialize` must carry the `Receipts` key (`ReceiptLedger.KEY`) through, and
`SaveData.sanitize` should run `ReceiptLedger.sanitize` on it. The ledger is plain
`{ { id = string, at = number } }`, so it survives a DataStore round trip.

The grant kinds live in `GRANTS` in the Script. The shipped `Currency` kind adds to
`profile.Wallet[Currency]`; point it at wherever the game keeps money (`EconomyService` session,
`simulator-economy.md`). A grant must not yield and must check everything before it changes
anything.

---

## The newer API: BindReceiptHandler

The docs (2026-12-02) describe `MarketplaceService:BindReceiptHandler(Enum.ReceiptType.DeveloperProduct,
handler, filter?)` as "a newer alternative that processes developer product receipts". It returns
`Enum.ReceiptDecision.Processed` or `NotProcessedYet`, can be bound per product id, and **takes
precedence**: a matching bound handler claims the receipt, and only unmatched receipts fall
through to `ProcessReceipt`.

- The same `ReceiptLedger.process` works for it: map `"Granted"` to `Processed`.
- **Do not half-migrate.** A catch-all bound handler silently takes every receipt away from
  `ProcessReceipt`. One mechanism per place, in one Script.
- It is also the only route for Robux transfer receipts. Not covered here.

---

## Game passes

The Script mirrors ownership onto a server-set attribute per pass, `Pass_<Name> = true/false`.

- **Lookup** on join: `UserOwnsGamePassAsync(userId, passId)` for every pass in Config, pcall'd,
  three tries with backoff. A failed lookup leaves the attribute nil, and perks check `== true`, so
  unknown counts as not owned.
- **Bought in this server**: the server's `PromptGamePassPurchaseFinished(player, passId,
  wasPurchased)`. The docs say this event "should only be listened to in a server script"; the client
  copy must never decide anything. `UserOwnsGamePassAsync` is cached by the engine and its cache
  can take minutes to update, which is why the event, not a re-query, sets the attribute.
- **Next join** it always reads true for a pass bought before joining (docs), and a refunded pass
  reads false. So never save pass ownership to a DataStore: Roblox is the record.
- **Perks that live on the character** (speed, a tool) are applied in `CharacterAdded` from the
  attribute, so they survive respawn. Perks that multiply income read the attribute at the moment
  of payout.
- `GetPassOwnershipAsync(player, passId)` is in the current API dump; the gamepasses source says
  `UserOwnsGamePassAsync` also counts active free trials. Neither was verified on the docs page
  here; read it before building a trial-aware shop.

---

## Prompting and the shop

- The client prompts: `MarketplaceService:PromptProductPurchase(player, productId)`,
  `PromptGamePassPurchase(player, passId)`. Prompting is harmless; granting is the server's job.
- **`PromptProductPurchaseFinished` never grants.** Docs: its firing "does not mean that a user has
  successfully purchased an item". Use it only to close a spinner.
- Show the price from `GetProductInfoAsync` (pcall it), not a number typed into the UI.
- Products can be bought outside the game (Store tab), so a product handler must not assume the
  player is standing at the shop. `PlaceIdWherePurchased` says where it was bought.
- Paid random items (eggs bought with Robux): odds panel and roll from one list, policy check
  first. See `simulator-economy.md`.
- Creating or editing products and passes over the MCP (`rbx-open-cloud-usage`) is an outward
  action: confirm with the user first.

---

## Testing it

- **Gates:** `ReceiptLedger` covers redelivery, failed save, missing profile, unknown product, a
  throwing handler, the cap and a corrupt ledger. Run `lune run test`.
- **Audit:** `rbx-process-receipt-misuse` over `Purchases.server.luau` and `DataService`.
- **Not provable headless:** a real receipt. Per roblox-liveops, Studio purchases are mock and
  Team Test never calls `ProcessReceipt`, so the real test is on a published test place: buy each
  product once, leave mid-purchase, rejoin, and read the `[Purchases] ... Granted (granted)` /
  `(already granted)` lines. A pass: buy it, check `Pass_<Name>` on the player.
- Every receipt prints one line with user, product, PurchaseId, decision and reason. A
  `NotProcessedYet (profile not loaded)` on join is the session lock or a slow load, not a bug in
  the handler.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| Granted twice | ledger missing, or id recorded after a yield | `ReceiptLedger.process` |
| Robux taken, nothing granted after a rejoin | `PurchaseGranted` returned before the save landed, then the server died | Granted only after `SaveNow` is true |
| Pending purchase never arrives | gave up at once on join (no timed retry) | wait for the profile |
| Every product silently stopped working | a second script set `ProcessReceipt`, or a catch-all `BindReceiptHandler` | one handler per place; grep both names |
| Receipts lost in a new place | no callback set early, so they auto-acknowledged | assign at top level, before any yield |
| Granted on cancel | grant on `PromptProductPurchaseFinished` | `ProcessReceipt` only |
| VIP perk missing after respawn | applied once at purchase | apply in `CharacterAdded` from the attribute |
| Refunded pass still works | ownership saved to a DataStore | re-check on join |

Where this differs from the sources: the grant decision is a pure Core module with specs (the
sources keep it in the handler), the profile wait on join and the save-before-Granted rule come
from the docs' retry rules, and `BindReceiptHandler` is new since the sources were written.

Facts checked against create.roblox.com MarketplaceService, 2026-12-02. Adapted from
nonlooped/roblox-suite roblox-gamepasses (MIT), 2026-12-02.
