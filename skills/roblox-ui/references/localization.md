# Localization: making a roblox-ui page survive translation

Written 2026-12-02. Roblox facts are from create.roblox.com, read that day:
`production/localization/automatic-translations`, `production/localization/localize-with-scripting`,
`studio/testing-modes` (Player Emulator), and the `GuiBase2d.AutoLocalize` and `StarterGui`
references. Ideas ported from two outside skill sets are credited where they are used:
AshExplained/roblox-skills `roblox-localization-accessibility` (MIT) and
gamedev-skills/awesome-gamedev-agent-skills `game-ui-ux` (Apache-2.0). Where a claim is not
from one of these, it says so.

---

## 1. What Roblox does for you, and what it does not

**Automatic Text Capture (ATC)** collects the strings players actually see from every text object
whose `AutoLocalize` is on (the default), into the experience's cloud `LocalizationTable`.
Captured strings can take days to show in the Translator Portal; capturing in Studio adds them
"within 1-2 minutes of encountering them".

**Automatic translation** then fills the BLANK entries of that table. It never overwrites a
translation someone wrote or locked. It is metered per character, per language ("hello" into
10 languages counts as 50 characters), from an initial quota and then a monthly one.

**18 languages** are auto-translated: Arabic, Chinese (Simplified), Chinese (Traditional),
English, French, German, Hindi, Indonesian, Italian, Japanese, Korean, Polish, Portuguese,
Russian, Spanish, Thai, Turkish, Vietnamese.

**ATC cannot capture:** default Roblox leaderboards and chat, player-owned items and tools,
images with text baked into them, and badge or pass names and descriptions pulled from the
platform. For a `TextBox` only the `PlaceholderText` is captured (its `Text` is assumed to be
the player's). Anything in that list is translated from a script (section 4) or not at all.

## 2. What must NEVER be translated

Mark these `"noLocalize": true` in the spec. `ui_build.py` then emits `AutoLocalize = false` on
the label (or the button caption), and `verify_ui --pseudo-loc` skips it:

- **Player names and display names**, and anything else a player typed (pet names, guild names,
  chat). The docs say to disable `AutoLocalize` for "a name or unique text entry". A name run
  through translation is wrong at best and offensive at worst.
- **Numbers and money as they change** (`1,250`, `x3`, `00:42`). They are written by code every
  frame; capturing them floods the table with one entry per value and burns quota. Format them
  with the translator instead (section 4) when the LOCALE should change the format.
- **Brand and product names**: the game's title, the currency's name if it is a brand, the
  developer's name, a named Robux product.
- **Codes and IDs**: promo codes, server codes, version strings, asset ids.
- **The `<unbound>` sentinel** never needs it - code replaces it before anyone sees it - but a
  label whose live text is always a name or a number should be `noLocalize` anyway, or ATC
  captures every value it ever shows.

Not translated by Roblox at all, so draw it as text, never into an image: anything on an icon
or a 9-slice. A "SALE!" baked into a PNG stays English in every language.

## 3. Text grows: design for it, then MEASURE it

- **Leave room.** Spanish runs about 30% longer than English on average and German longer still
  (Roblox `studio/testing-modes`); gamedev-skills `game-ui-ux` gives ~30% for German. Short
  strings grow proportionally MORE (a one-word button can double). [the short-string point is
  common localization practice, not from these sources]
- **Prefer an icon plus a short word** for anything repeated (AshExplained). Icons do not need
  translating; long sentences do.
- **Keep copy short and plain; no idioms or puns** that only work in English (AshExplained).
- **Wrap, do not shrink.** A caption that may grow should be `"wrap": true` with a box two
  lines tall. TextScaled shrinks without limit, which is how a German label turns into a smear
  while every English check passes.
- **Accents are taller.** `Ä`, `É`, `Ñ` sit above the cap height; Vietnamese stacks two marks.
  A box sized to "BUY" can clip "ÄNDERN".

**The gate.** `verify_ui.py --pseudo-loc` (or `"pseudoLoc": true` in a spec) re-runs `text_fit`
on a pseudo-localised copy of every translatable string - 40% longer by default
(`--pseudo-loc 0.6` for 60%), every vowel accented with a Latin-1 glyph - against the same
two floors: 55% of the designed size and 11pt on the worst device. A failure is `loc_fit`.
The settings page from `scripts/settings_page.py` gates itself this way.

What the gate cannot see: CJK, Thai, Arabic and Hindi glyph widths and line heights (it
measures Latin text with the page's font, and Roblox falls back to other fonts for those
scripts), and real translations, which can be longer or shorter than +40%.

First sweep, 2026-12-02, 128 specs across 15 projects: of the 78 that pass `verify_ui` today,
**45 fail at +40%**, almost all on the 11pt floor (a caption that fits English at 12pt falls
to 10pt). That is why it is opt-in for old pages and on by default for new settings pages.

**In Studio.** Test > Player Emulator has **Locale** (play as another language), **Pseudolocalize**
(swaps characters, so any string that stays plain English is one that is not localized) and
**Elongate** (a slider that lengthens every string). Run the page there once with Elongate at
40% before trusting a page in another language; it is the in-engine version of `loc_fit`.

## 4. Text code writes: use the translator, not string concatenation

```lua
local LocalizationService = game:GetService("LocalizationService")
local Players = game:GetService("Players")

-- Async and can fail on a bad connection: always pcall, and fall back to the source text.
local ok, translator = pcall(function()
	return LocalizationService:GetTranslatorForPlayerAsync(Players.LocalPlayer)
end)

local function t(key: string, args: { [any]: any }?, fallback: string): string
	if ok and translator then
		local good, text = pcall(translator.FormatByKey, translator, key, args or {})
		if good then
			return text
		end
	end
	return fallback
end

label.Text = t("Shop_Owned", { Count = 3 }, "Owned: 3")
```

- **Keys, with parameters, in the table**: source `"You have {Count:int} coins"`, called with
  `{Count = 500}`. Positional `{1:int}` works too, passed as `{500}`. The `:int` / `:fixed`
  suffix formats the number for the locale. NEVER build `"You have " .. n .. " coins"`: word
  order differs by language, and every value becomes a new captured string.
- `translator:Translate(context, text)` translates a whole source string, with the table's
  Context column choosing between two translations of the same English word.
- When the player changes language mid-session, listen to
  `translator:GetPropertyChangedSignal("LocaleId")` and re-render: auto-translated text follows
  the change, but "scripted localization changes that have already rendered" do not.
- Localized IMAGES and SOUNDS are table entries too (source and target asset ids by key).

## 5. Right-to-left and emoji

- **Arabic is one of the 18 auto-translated languages**, so a game that ships with automatic
  translation on ships RTL text. What this skill checks for RTL is nothing: the renderer and
  `verify_ui` lay text out left to right. **Unverified until an emulator run:** how a
  `TextXAlignment.Left` caption looks in Arabic (it stays left-aligned; a mirrored layout is not
  automatic), and whether mixed Arabic + numbers order correctly in a given label. Check one page
  in the Player Emulator with the Arabic locale before shipping to that market.
- **Do not mirror the layout** for RTL unless the page is built for it. Thumbstick, jump and the
  player list do not move, so the safe zones `verify_ui` enforces stay where they are.
- **Emoji are not a substitute for icons.** They render from the platform's font, differ between
  iOS, Android, Windows and console, carry no `TextStrokeTransparency`-style outline, and an
  emoji in a captured string is sent for translation. Use a drawn glyph (`scripts/glyphs.py`) or
  an icon. [practice, not from the sources above]

## 6. Checklist for a page that will be translated

1. Every label that holds a name, number, code or brand: `"noLocalize": true`.
2. Every caption that may grow: `"wrap": true`, two lines of height.
3. `verify_ui.py <spec> --pseudo-loc` passes (no `loc_fit`).
4. No text in any image the page uses.
5. Code-written text goes through `FormatByKey` with parameters, inside `pcall`.
6. One run in Studio's Player Emulator: Elongate 40%, then Pseudolocalize (anything still plain
   English is not being localized), then one RTL locale if Arabic is a target.
