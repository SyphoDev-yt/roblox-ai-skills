# Roblox analytics, monetisation and testing facts (researched 2026-10-15)

Primary sources only (create.roblox.com docs, raw Roblox/creator-docs GitHub, DevForum). Every URL below was opened. "Unconfirmed" = not found in a primary source I read.

## 1. AnalyticsService API

Source: https://create.roblox.com/docs/reference/engine/classes/AnalyticsService

Signatures (all return `()`, all server-side):
- `LogOnboardingFunnelStepEvent(player: Player, step: number, stepName: string, customFields: Dictionary = nil)`
- `LogFunnelStepEvent(player: Player, funnelName: string, funnelSessionId: string, step: number = 1, stepName: string, customFields: Dictionary = nil)`
- `LogEconomyEvent(player: Player, flowType: Enum.AnalyticsEconomyFlowType, currencyType: string, amount: number, endingBalance: number, transactionType: string, itemSku: string, customFields: Dictionary = nil)`
- `LogProgressionEvent(player: Player, progressionPathName: string, status: Enum.AnalyticsProgressionType, level: number, levelName: string, customFields: Dictionary = nil)`
- `LogProgressionStartEvent / LogProgressionCompleteEvent / LogProgressionFailEvent(player: Player, progressionPathName: string, level: number, levelName: string, customFields: Dictionary = nil)`
- `LogCustomEvent(player: Player, eventName: string, value: number = 1, customFields: Dictionary = nil)`
- Deprecated: FireCustomEvent, FireEvent, FireInGameEconomyEvent, FireLogEvent, FirePlayerProgressionEvent.

Limits table ("Event tracking limitations", limits reset daily) - https://create.roblox.com/docs/production/analytics/event-types
- Global rate limit: 120 + (20 x CCU) AnalyticsService requests per minute (economy, funnel, custom events).
- Funnels: 10. Steps per funnel: 100. Custom event names: 100.
- Custom fields: 3; unique values unlimited but after 8,000 combined values they group as "Other".
- Economy resource types: 10; transactionTypes grouped as "Other" after 20; itemSkus grouped as "Other" after 100.
- Events roll off the dashboard 90 days after last data received.
- Data delay: charts "typically take 24 hours to appear"; the View Events tool shows near-real-time recent events.
- Note: the economy page says the dashboard lets you add "up to five currencies" (https://create.roblox.com/docs/production/analytics/economy-events) vs 10 resource types in the limits table; conflict, unresolved.

Funnels - https://create.roblox.com/docs/production/analytics/funnel-events
- Server only, published games only: not from the client or Studio.
- Tracks the 10 most recent unique funnelSessionId values per user per funnel; one-time funnels (onboarding) need no session id; recurring (shop) funnels should use a GUID; upgrade funnels can use e.g. `<playerId>-<itemId>`.
- Only the first instance of a repeated step counts (repeats still count toward the rate limit). Skipped steps are treated as completed. Step progress expires after 180 days of inactivity.
- To start a funnel on join, log step 1 in PlayerAdded. Validate step numbers on the server.
- Dashboard: Funnel page of Analytics; filters apply only to step 1; attributed to the cohort of the day the player entered.

Custom fields - https://create.roblox.com/docs/production/analytics/custom-fields
- Keys: `Enum.AnalyticsCustomFieldKeys.CustomField01/02/03.Name`; anything else ignored. Values must be strings. Supported on economy, funnel and custom events. 8,000 unique combinations across the three.

Custom events - https://create.roblox.com/docs/production/analytics/custom-events
- Up to 100 custom events; server only, published only, not Studio; "may take up to 24 hours" (aggregated daily); shown on the Explore page.

Progression events: signatures confirmed; dashboard location and per-progression limits UNCONFIRMED (no dedicated page read).

## 2. Creator Dashboard analytics

- Dashboard sections: Overview, Retention, Engagement, Acquisition, Demographics, Feedback, Monetization (with sales data), Explore; Funnel and Economy pages unlock when those events are tracked. Demographics covers age group, gender, country and language for MAU. Dashboard eligibility: >10 DAU and 10 play hours for 7 consecutive days. - https://create.roblox.com/docs/production/analytics/analytics-dashboard
- Retention: D1, D7, D30; daily cohorts (10 days) and weekly cohorts (10 weeks); plus 7D playtime/user, 7D payer conversion, 7D and 30D revenue per user. A dip after a large influx of new users is "typical and temporary". - https://create.roblox.com/docs/production/analytics/retention
- Retention by acquisition source (Breakdown > Source) and selectable benchmark set (similar experiences vs genre), announced 16 Oct 2025; benchmarks do not affect Home recommendations. - https://devforum.roblox.com/t/analytics-view-retention-by-acquisition-source-and-select-your-benchmark-set/4010157
- Monetization: revenue split by developer products, passes, commissions; payer conversion rate (% of DAU who pay); paying users; ARPPU; ARPDAU; drill-down into developer products, passes, avatar items, subscriptions, immersive ads, creator rewards. "A high ARPPU and low ARPDAU suggest revenue comes from a limited user subset." - https://create.roblox.com/docs/production/analytics/monetization
- Benchmarks (official): need 100+ DAU; similar-game benchmarks for Retention (all), Engagement (avg session time), Monetization (ARPPU, ARPDAU, conversion), Acquisition (play-through rate), shown as 50th-90th percentile band, updated daily. Docs' worked example: D1 band 12.11%-18.73% (i.e. median similar game ~12%, top 10% ~19%) - this is an illustrative example, NOT a published platform-wide target. Overall-success KPIs benchmark against top 1000 by playtime (tiers Top 200/500/1000), excluding games <30 days old. - https://create.roblox.com/docs/production/analytics/analytics-dashboard
- Official platform-wide "good" D1/D7 numbers: UNCONFIRMED (none published; your real band is per-experience on the dashboard).

## 3. Official feedback + AI summaries (Roblox ships this)

- Feedback dashboard (Audience > Feedback): upvote/downvote trend (7/30/60/90 days or custom) and a detailed view of written comments from players who rated the game on its details screen (rating, device, platform, comment; text-filtered; can report/hide; CSV export). Votes from 1 Feb 2025, comments from 17 Mar 2025. - https://create.roblox.com/docs/production/analytics/feedback
- AI: Assistant weekly/monthly analytics reports (built with Gemini 2.5, require 1000+ DAU) include a feedback section of "top requests and takeaways"; a player feedback report (built with Meta Llama 3, requires at least 20 feedback comments) covers what users like, suggested improvements and feature requests; opened via "See full report" on the AI summary insight in the Feedback dashboard. Roblox warns these "can make mistakes". - https://create.roblox.com/docs/assistant/analytics-assistant
- So: the video's in-game ProximityPrompt mailbox is a custom system; Roblox's own equivalent is rating comments + AI feedback report (no developer API for collecting in-game free text found - UNCONFIRMED that none exists).

## 4. Limited-stock items

- Developer products have no stock/quantity setting; they are repeatable purchases, price 1 to 1,000,000,000 Robux. - https://create.roblox.com/docs/production/monetization/developer-products
- Real Roblox Limiteds are avatar (Marketplace/UGC) items: fixed quantity; paid Limiteds max 3,000 copies, free Limiteds no max (restockable unless Resellable is enabled); optional per-user copy limit (can only be raised later); sale location "Marketplace and All Experiences" or "Experience By Place ID (API Only)" (original stock sold only in that experience); price set against a dynamic price floor. - https://create.roblox.com/docs/marketplace/publish-to-marketplace
- Selling an avatar item in-experience earns the game owner 40% (creator 30%). - https://create.roblox.com/docs/marketplace/marketplace-fees-and-commissions
- An in-game "1,000 stock" pet/item is therefore a custom server-side global counter (DataStore/MemoryStore) on top of a developer product; no Roblox primitive for it (mechanism is inference, not a doc statement).
- Policy: "Don't claim that a subscription or item is almost out of stock or only available for a short time if it isn't true"; no auto-restarting countdowns; no permanent "deal of the day"; real limited-time items are fine. - https://create.roblox.com/docs/production/monetization

## 5. Monetisation policy constraints

- Paid random items (Robux or paid in-game currency, incl. eggs/chests/wheels, enhancements, combinations, luck boosts/pity): show all outcomes with numerical percentage odds summing to exactly 100% BEFORE spend (including indirect keys/tickets); descriptive "Info/Details" label, a bare (i) is not enough; boosted odds must update dynamically. Free-earned random rewards don't need odds. - https://create.roblox.com/docs/production/monetization/paid-random-items
- If `ArePaidRandomItemsRestricted` is true: offer a free path, a predetermined disclosed order, direct purchase at expected value, hide/remove, block with an error, or move the user out. If `IsPaidItemTradingAllowed` is false, the user must not be able to trade paid outcomes. - same URL
- `PolicyService:GetPolicyInfoForPlayerAsync(player)` returns AreAdsAllowed, ArePaidRandomItemsRestricted, IsContentSharingAllowed, IsEligibleToPurchaseCommerceProduct, IsEligibleToPurchaseSubscription, IsPaidItemTradingAllowed, IsPhotoToAvatarAllowed, IsSubjectToChinaPolicies, AllowedExternalLinkReferences (legacy, always empty), IsEndlessContentLoadAllowed, IsEndlessContentAutoplayAllowed; yields, wrap in pcall; errors if >100 calls are pending. - https://raw.githubusercontent.com/Roblox/creator-docs/main/content/en-us/reference/engine/classes/PolicyService.yaml (summary page: https://create.roblox.com/docs/reference/engine/classes/PolicyService)
- "Dark pattern" guidance (Roblox does not use that term on the page): no misleading/confusing/pressured purchases; discounts must be genuine (not always "on sale", not ultra-short); no fake scarcity or fake timers; promotions suitable for all audiences by default; avoid pushy urgent messages to minors ("GET IT NOW" -> "View Item", "BUY BEFORE IT'S GONE!" -> "Open Shop"). - https://create.roblox.com/docs/production/monetization
- 18+: higher DevEx rate for certain purchases by US players verified 18+ (see 6). Other 18+ monetisation rules: UNCONFIRMED.

## 6. DevEx and creator share

- DevEx standard rate: 0.0038 USD per Earned Robux ($114 per 30,000) since 5 Sep 2025 10am PT; Robux earned before that cash out at 0.0035 and are paid first. Higher rate 0.0054 for developer products, passes, subscriptions and private servers bought by US players verified 18+ in eligible games. Minimum 30,000 Earned Robux, age 13+, one request per calendar month. - https://create.roblox.com/docs/production/monetization/developer-exchange
- Developer product sale: "You receive 70% of Robux spent" (30% Marketplace Fee). - https://create.roblox.com/docs/get-started/monetization ; also "Creators generally earn 70% of anything they sell in Robux" - https://create.roblox.com/docs/production/earning-on-roblox
- Worked: 100 Robux product -> 70 Earned Robux -> $0.266 at 0.0038 (arithmetic, not a doc statement).

## 7. Studio vs live testing

- Studio modes: Play / Play Here / Run; Server & Clients up to eight clients ("1-2 is usually sufficient"); Team Test (one session at a time); Network Simulator adds latency, jitter, packet loss. No doc guidance found on test places/private servers. - https://create.roblox.com/docs/studio/testing-modes
- DataStores: blocked in Studio until "Enable Studio Access to API Services"; Studio then hits the SAME live data; keep it off for live games and enable only for "a separate test version of the game"; all places in one experience share data stores. - https://create.roblox.com/docs/cloud-services/data-stores
- MemoryStore: "isolated between Studio and production"; same quotas but user-based quota is tiny with one Studio user; slightly higher latency/errors in Studio. Quotas: 64 KB + 1.2 KB x users memory; 1000 + 120 x CCU request units/min; max expiry 3,888,000 s (45 days). - https://create.roblox.com/docs/cloud-services/memory-stores
- Analytics events do not send from Studio at all (sections above) - funnels/economy/custom events can only be verified on a published place.
- Purchases in Studio are mock (no charge, ProcessReceipt fires, don't persist between sessions) - DevForum 12 Jul 2016: https://devforum.roblox.com/t/mock-purchases-in-studio/26974
- Known gap: in Team Test, dev product purchase succeeds but ProcessReceipt is never invoked; Roblox staff: "isn't something we're planning to fix in the short term" (report 8 Oct 2025). - https://devforum.roblox.com/t/marketplaceserviceprocessreceipt-is-not-called-in-team-test/3983692
- Official guidance recommending a separate published test place/experience beyond the DataStore note: UNCONFIRMED.
