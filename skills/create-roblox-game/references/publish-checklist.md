# Publish and compliance checklist (stage 12, before a game goes public)

Run this before any release action: the first release, an update that changes content,
"Publish As", or an audience change. Every line is a yes/no. One NO = NOT READY.
The verdict is one of READY / NOT READY / READY WITH ACCEPTED RISK (the risk is named,
and only the user accepts it).

Facts checked against the current Roblox docs on 2026-12-02. The older
`content-maturity` and `publish-experiences-and-places` pages are SUPERSEDED: cite the
pages below. Rules change; if a line here matters to a decision, re-open its source.

Every step that changes something outside the PC (publish, audience, social links,
questionnaire answers, server restart, a product or price outside the agreed design) is
an OUTWARD action: the user says yes to each one in chat first.

**Developer products in the agreed design: you can make them yourself** once the user has
agreed the design and its prices. POST
`https://apis.roblox.com/developer-products/v2/universes/{universeId}/developer-products`
as a multipart form (name, description, price, isForSale) with `x-api-key` from an Open
Cloud key that has developer-product write scope for that universe (for a group game, the
group's key; env var name in `LOCAL.md`), never printed; a key without that scope returns 403. List with GET
`.../developer-products/creator`. Ad placements and the Rewarded Video toggles have no API
and stay with the user.

## A. Roblox will not let it release without these

| # | Check | Source |
|---|---|---|
| A1 | The owning account is in good standing, at least 2 days old, and has passed the age check (facial estimation or ID). | [publish-games-and-places](https://create.roblox.com/docs/en-us/production/publishing/publish-games-and-places.md) |
| A2 | Name, description and genre are set (the questionnaire cannot start without them). Description is 1000 characters or fewer (count characters, UTF-16 units and bytes before handing it over), no "like and favourite" ask, no community-links line, event block first then one-line emoji bullets, saved as `work/store/STORE_PAGE_<name>.txt` with the old one kept. Store text, titles and player announcements sell the game itself; how it was made is not a selling point to players. | [content-ratings](https://create.roblox.com/docs/en-us/production/promotion/content-ratings.md) |
| A3 | The Content Ratings Questionnaire (IARC) is answered. First question only gives "Content May Vary" = age-checked 16+ only. For all ages (Kids/Select) the FULL questionnaire must give Minimal, Mild or Moderate. Unrated games are restricted for every player. | content-ratings |
| A4 | All-ages release only: 2FA on, verification done, one of (2 months Plus/Premium, the 1,000 Robux refundable fee, or the 50,000 Robux expedited review), and the Kids/Select evaluation passed. | publish-games-and-places |
| A5 | The answers still match the content after THIS update. Any changed answer = resubmit before release. | content-ratings |
| A6 | Under 5 never-released games released today (daily cap). | publish-games-and-places |

## B. Things that get a live game moderated or removed

| # | Check | How to prove it | Source |
|---|---|---|---|
| B1 | Every piece of player-written text shown to anyone (pet names, plot signs, nametags, notes, mailbox) goes through `TextService:FilterStringAsync` then `GetNonChatStringForBroadcastAsync` / `ForUserAsync`, failing closed. Unfiltered = removed until fixed. | grep the source for TextBox / `.Text =` fed by a player string; each path reaches the filter (roblox-code `references/text-filtering.md`) | [text-filtering](https://create.roblox.com/docs/en-us/ui/text-filtering.md) |
| B2 | Paid random items (eggs, crates, spins, incl. ones bought with keys/tickets): every outcome listed with % odds summing to exactly 100; a pop-up list's button says "Info"/"Details" (an (i) icon alone fails); luck boosts state their effect in numbers and the shown odds update while active. | open the shop page in Studio; liveops stage 4 HOLDs must be clear | [paid-random-items](https://create.roblox.com/docs/en-us/production/monetization/paid-random-items.md) |
| B3 | `PolicyService:GetPolicyInfoForPlayerAsync().ArePaidRandomItemsRestricted` is read, and restricted players get one of the listed treatments (free path, fixed order, direct purchase, hide, block). | grep for `ArePaidRandomItemsRestricted` | paid-random-items, [monetization](https://create.roblox.com/docs/en-us/production/monetization.md) |
| B4 | No playable or simulated gambling. No alcohol in geometry, sign text, names or ids for a general-audience game (alcohol is 18+). No tobacco, drugs, sexual content or dating. | grep names/labels for `rum|beer|wine|ale|keg|sake|saloon|tavern|pub|bar|casino|bet` | content-ratings |
| B5 | No social or Discord links or invites inside the game (text, signs, UI, decals). Links live only in the details page's Social Links. | grep for `discord|\.gg|youtube\.com|tiktok|twitter|x\.com` in source and UI specs | [social-media-links](https://create.roblox.com/docs/en-us/production/promotion/social-media-links.md) |
| B6 | No strong language in any asset or metadata (even Restricted games). | grep store text, UI text, asset names | [configure-games](https://create.roblox.com/docs/en-us/projects/configure-games.md) |
| B7 | No fake discounts, false countdowns or false scarcity in the shop. | read every shop string | monetization |
| B8 | Every asset id is owned by the game's owner (or Roblox) and has passed moderation; no copied third-party look, logo or name (an anime, a league, a parent game's exact title). | list ids from Config + the asset manifests; feasibility dimension 10 for IP | community checklists (MIT) |

## C. Settings (Creator Dashboard)

| # | Setting | Note |
|---|---|---|
| C1 | Genre and subgenre | Can be changed once every three months; Roblox may reassign. [experience-genres](https://create.roblox.com/docs/en-us/production/publishing/experience-genres.md) |
| C2 | Audience, age and region access, chat strong-language setting | Audience > Access Settings / Communication Settings (configure-games) |
| C3 | Supported devices, max players, server fill | Not covered by the current docs read on 2026-12-02: check the dashboard itself and record what you set. Max players must match the design (bots fill rounds). |
| C4 | Private servers | Only after the game is public; not with paid access; a price change cancels every subscription. [private-servers](https://create.roblox.com/docs/en-us/production/monetization/private-servers.md) |
| C5 | Social links | Engagement > Social Links, up to 3; owner must be age-verified 16+. Only link accounts that suit the game's audience. |
| C6 | Store page | Icon and thumbnails made from real renders of the game; description per the store-text rules. |

## D. Release hygiene (from the community checklists, MIT)

- Save is not Publish. Stamp a build attribute (e.g. `workspace:SetAttribute("Build", "<git sha or date>")`) and log `game.PlaceVersion` on server start, so a live server can be matched to a build.
- Close stale Studio windows before publishing; an old window can publish over a newer version.
- Publish to the TEST place first, run the play matrix there (receipts are real only on a published place), then the main place.
- Restart servers when the save format or remotes changed (an old server talking to new clients breaks). The restart is an outward action.
- After release: `roblox-game-health` with `design/health.json`.

## Before calling it READY

Run, in order: `liveops.py check --dir <game> --release`, Roblox's `rbx-process-receipt-misuse`
on any game with developer products, `rbx-convert-to-streaming` for big maps, and
`rbx-device-simulator-lua` for the UI (routing: `roblox-code/references/roblox-official-skills.md`).
Write the verdict and each row's result to `design/publish_check.md`.

Sources: Roblox Creator Docs (pages above, read 2026-12-02). Release hygiene ideas from
TabooHarmony/roblox-brain `roblox-publish-checklist` (MIT, (c) 2026 TabooHarmony) and
AshExplained/roblox-skills `roblox-policy-compliance` (MIT, (c) 2026 AshExplained).
