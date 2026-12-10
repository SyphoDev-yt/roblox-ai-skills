---
name: roblox-ui
description: Build Roblox game UI headlessly - HUD overlays, shops, inventories, quest lists, settings - from a JSON spec, and generate the icon set that goes in it. Emits a PNG mockup, a Rojo .model.json and a Luau builder from ONE resolved tree, so the preview cannot drift from what ships. Use whenever the user wants a Roblox GUI, menu, shop UI, HUD, inventory screen or UI mockup made rather than clicked together in Studio, wants game icons generated, wants a UI built from a theme file, wants a settings page (camera shake, reduced flashing, text size, volumes), gamepad/console navigation or translation-ready text, or asks why their UI looks flat, breaks on mobile or in portrait, or renders differently in Studio than in the design.
---

# Roblox UI, headless

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

> **KAGGLE IS OFF (2026-10-19). Do not use it for any stage.** Its terms only allow
> personal, non-commercial, ML/data-science use, and running these skills' GPU
> stages there got the author's account banned for "resource abuse". Never make a
> second Kaggle account either. See the notice at the top of `roblox-3d-model`
> for the routes to use instead.

## Quick start: your first HUD in one minute

`examples/coin_hud.json` is a complete, passing spec (a coin counter, top-left).
Copy it next to your game, change it, and build:

```bash
python scripts/ui_build.py examples/coin_hud.json --out build    # PNG + .model.json + Luau
python scripts/verify_ui.py examples/coin_hud.json               # layout, text fit, touch sizes
```

- `"theme": "default"` uses `references/theme.json`. To restyle, copy that file
  next to your spec, edit it, and set `"theme": "mytheme.json"` (see Themes below).
- A label your code fills in at runtime ships as `"<unbound>"` and lists its
  longest real values in `"samples"`, which is what the text-fit check measures.
- Icons need an icons folder passed with `--icons`; leave them out until you have one.

Two halves that meet in the middle: **procedural structure** (about 80% of what
reads as modern Roblox UI needs no image at all) and a **generated icon set** for
the part that does.

Design numbers live in `references/ui-recipes.md`, measured from Roblox staff
posts and four community guides. Read it before inventing a value.

---

## The one idea this skill is built on

**A mockup drawn in a design tool is a picture of a UI, and it drifts.** So there
is no design tool here. One JSON spec resolves to one tree, and that tree emits:

| Output | What it is for |
|---|---|
| `Page.png` | The fast local probe. Sub-second, no Studio, no plugin. |
| `Page.model.json` | The deliverable. Drops into a Rojo project. |
| `Page.lua` | The transport. Paste into `execute_luau`, no Rojo session needed. |

The PNG cannot disagree with the `.model.json` about a size, a colour or a
layout, because neither is authored: both are rendered from the same resolved
tree. The Studio screenshot stays ground truth for what the renderer
approximates (font metrics, gradient banding).

This is the UI stage's version of the 2D concept gate in `roblox-3d-model`: put
the checkpoint where judging is cheap and reliable. UI is the only stage that is
natively 2D, so what you screenshot is what ships.

---

## A PLACEHOLDER MUST BE A STRING THE LIVE CODE CAN NEVER PRODUCE

**Never use `--`, `0`, `...`, `—` or an empty string as a dynamic label's
placeholder. Use a sentinel like `<unbound>`.** And then gate on it: every label
carrying the sentinel must be named by some controller, or the build fails.

Measured in a real build. A shipped HUD had four labels - an ammo counter and three
rows of a freezing panel - that **no line of code anywhere could write**. The
ammo count lived in a server-side table that was never broadcast; the freezing
rows were fed from a roster that did not carry a frozen flag. They rendered `--`
for entire runs, in front of the user, while sheep actually froze to death.

Nothing caught it, and the reason is the interesting part:

- `verify_ui.py` passed, because it checks **layout** - nothing touching, nothing
  off-centre, no box round a button. A dead label is laid out perfectly.
- The PNG mockup agreed with the game, because **both are drawn from the same
  tree**. That agreement is this skill's core strength and it is exactly why it
  cannot see this class of bug.
- `--` **reads as a plausible empty value.** It looks like "no ammo yet", not
  like "this label is wired to nothing". A sentinel that no formatter could ever
  emit turns a silent defect into an obvious one on the first screenshot.

The gate is about twenty lines: walk the built `.model.json`, collect every named
node whose `Text` is the sentinel, and require the name to appear in the client
source. Two shapes count as a reference - the literal (`"AmmoCount"`) and an
**assembled** one (`` `BankRow{i}` .. "Name" ``), so split the name on digit runs
and require each segment; a name with no digits must appear literally. Getting
that wrong matters: a first version understood only the literal form and reported
ten *working* labels as dead. **A gate that cries wolf gets switched off, which
is worse than not having one** - so when a new check disagrees with something you
have seen working in game, the check is wrong until proven otherwise.

Then prove the gate fails. Rename one binding, watch it go red, put it back. A
check that cannot fail is not a check.

**A published server shows placeholders that Studio never does** (measured on a
launched game). Studio loads the save at once; a live server waits on the DataStore,
so every label built as a placeholder sat on screen at launch. Keep any UI driven by
server state hidden (or neutral) until the first State is drawn, with an 8 s fallback so
a lost State cannot hide the HUD for ever. Never scroll or measure against a layout on
the same frame as a State (a `UIListLayout` settles a frame later: re-apply at
0.1/0.4/1/2 s), and never size anything from a button that animates: its press/hover
`UIScale` changes its `AbsoluteSize` (4 slots became 5 on a tap). Size from the HUD
canvas `UIScale`. The remote side of the same bug is in `roblox-code/references/traps.md`
(the first listener takes the queued State).

## Read this first: seven things that will bite

**1. CLIP takes 77 tokens and truncates the rest SILENTLY.** The first icon batch
sent 161. Every isolation clause - "single object", "plain grey background", "no
text" - was cut before the model saw it, and four prompts came back as scenes and
pattern wallpaper. One warning line in a log was the only sign. `kaggle_run.py` (in
`roblox-3d-model`) refuses to push an over-budget prompt, and the framing that decides
usability goes in the prompt HEAD, ahead of the subject.

**2. The Kaggle client RETURNS errors, it does not raise them.**
`dataset_create_new` on an existing dataset returns `status="error"` and the old
code caught only exceptions, so the fallback to `dataset_create_version` never
ran and the dataset sat on version 1 forever. Every reroll silently regenerated
the FIRST batch's prompts, on time, looking plausible. Prompts now carry a
`batch_id`, the kernel echoes it, and `fetch` refuses a mismatch.

**3. `ClipsDescendants` and ROTATED elements: mostly FIXED by Roblox (2026-12-03).**
Until September 2026, rotated descendants were not clipped, so an angled chevron
header threw diagonal bands across the viewport. Since 2026-09-24
`StarterGui.ClipsDescendantsSupportsRotation` defaults to Enabled, and from November
2026 the new behaviour is permanent: rotated children ARE clipped. What remains: a
rotated PARENT still cannot clip its children unless it sits in a `CanvasGroup`. A
`UIGradient` with a hard transparency step (the angle drawn as a gradient on the
unrotated element) still works and needs neither.

**4. Do not chroma key a generated icon.** Keyers compare Cb/Cr and magenta
shares the Cr axis with red, so a magenta key eats the reds and pinks that fill
an icon set. Generate on flat grey and flood fill from the border instead: this
style has a thick opaque outline, so the fill stops dead at the artwork.
`icon_cutout.py` does it.

**5. A dark stroke of 4 is a HEADING value.** Applied to 24px brown body text on
a cream panel it reads as mud. `textStroke` is explicit per label, and 0 is the
right answer for small dark text.

**6. THE PNG AND THE .model.json CAN AGREE ON EVERY VALUE AND STILL DISAGREE ON
ARRANGEMENT.** This is the one real limit of the "same tree" guarantee, and every
instance of it was found by a Studio render, never by the preview:

- Shadow and Face as SIBLINGS meant a `UIListLayout` gave each shadow its own
  cell - four tabs rendered as eight. Each element is now wrapped so the wrapper
  is the single layout item.
- The decorative `Highlight` frame inside a laid-out face claimed a slot and
  shoved price text out of its button. `UICorner`/`UIGradient`/`UIStroke` are not
  `GuiObject`s so layouts ignore them; only a Frame is caught.
- No `LayoutOrder` meant a grid came back in arbitrary order.
- `TextScaled` fills the whole label box while the renderer uses
  `height * textScale`, so Studio text ran large until a `UITextSizeConstraint`
  capped it.

- `TextScaled` **does not overflow, it SHRINKS** - without limit. So the symptom
  of text that does not fit is never text outside a frame, it is text that has
  quietly become unreadable. The renderer now shrinks to fit exactly as Roblox
  does, and `verify_ui`'s `text_fit` check measures how far each label had to
  shrink and fails below 55% of its designed size or 11pt on the worst device.
  It caught three on the first run, all descriptive text sized for a monitor.

**Render one page in Studio before trusting a set of them.**

**7. Never replace a directory inside a cloud-synced folder.**
`mv` plus `cp -r` made the sync client write conflict copies named
`<file>-<machine name>.png` holding the NEW images while the OLD files kept the
canonical names. 37 icons updated, 4 silently did not, and it surfaced only as two
stale icons in a screenshot. Copy file by file.

---

## Workflow

### 1. Icons

Every icon in this skill is generated or drawn by the skill itself (no third-party
icon pack is needed). A page builds before any icon exists: an `icon` element with no
matching PNG is skipped in the preview and carries a named placeholder in the emitted tree.

**Generate on Cloudflare, not on a GPU.** Measured on the same prompts:

| | Kaggle / SDXL | Cloudflare / FLUX.1-schnell |
|---|---|---|
| Per icon | 59s | **1.2s** |
| 33-icon set | ~40 min | **~40s** |
| Rejected by the checks | 12 of 38 | **0 of 33** |

The reason is hardware, not prompting. Kaggle hands out a Tesla P100 (sm_60,
2016) or a T4, with no way to choose, and **neither supports bf16** - which every
current model is built around. A 12B FLUX-class model dies with CUDA OOM on that
card even with CPU offload. Cloudflare runs it on their hardware and returns a
PNG.

    python scripts/gen_icons_cf.py --manifest <your icons manifest>.json --out <project>/_cf_raw
    python scripts/icon_cutout.py --in <project>/_cf_raw --out <project>/icons --size 256 --sheet <project>/icons_sheet.png
    python scripts/glyphs.py --out <project>/icons --size 256
    python scripts/upload_icons.py --icons <project>/icons --map <project>/icons.json
    python scripts/gen_icon_bank.py --map <project>/icons.json --out <game>/src/shared/Config/UiIcons.luau

`references/icons.example.json` shows the manifest format (a shared `style`
anchor plus one short subject prompt per icon). Needs `CF_ACCOUNT_ID` and
`CF_API_TOKEN` (Account > Workers AI > Read). The
budget is **10,000 neurons/day**, and the MEASURED cost is **~141 neurons per
1024px 4-step image**, so about **70 images/day**. The published per-tile formula
predicts 57.6 and is 2.4x optimistic - trust the dashboard, not the price list.

Two operational facts: the endpoint takes **only `prompt` and `steps`** (width,
height and seed return HTTP 400, so there is **no seed** and a reroll is a real
reroll), and the safety filter throws false positives - "one metal grain silo
tower" came back NSFW, which needs a **reword, not a retry**.

Then **look at the sheet**. The check that matters is `extra_objects`: image
models pluralise small nouns, and a sheet of seven chickens passes every colour
statistic ever written. A multi-object generation is CROPPED to the best object
plus anything clustered with it, and flagged `SALVAGED` so it gets looked at.

**SYMBOLS ARE DRAWN, NOT GENERATED**, and that held for every model tried.
`glyphs.py` draws close, tick, heart, star, lock, plus, minus and arrow with a
dilation-based uniform outline. Generated attempts returned a scribble for the X,
a down-arrow for the tick and a games controller for the heart. Geometry is not
an image-generation problem, and a drawn set is consistent by construction.
`badges.py` draws round type/element badges and a rock-paper-scissors cycle wheel the
same way.

The icon bank (`gen_icon_bank.py`) exists because `ui_build.py` strips Content-typed
properties from the `.model.json` by default (a live Rojo plugin died on one): every
ImageLabel carries an `IconName` attribute and a client controller applies the id from
the bank. `verify_icon_wiring.py` proves every ImageLabel will actually get a picture.

Kaggle is OFF for everything, icons and meshes alike (see the notice at the top):
its terms ban this use. Use the Cloudflare route above.

### 2. Pages

Write a small spec generator (a Python script that builds the dicts with
`scripts/ui_kit.py`), not five hand-edited JSON files. A typical set is five
pages: HUD, shop, inventory, quests, settings.

```bash
python scripts/ui_build.py specs/shop.json --out mockups --icons icons \
    --png --model --luau
```

Elements: `panel`, `button`, `frame`, `label`, `icon`. Containers take
`layout: {type: list|grid, ...}`, `padding` and `aspect`. Sizes and positions are
UDim2 `[sx, ox, sy, oy]` with an `anchor` - Roblox's rules, not CSS. An `icon`,
`panel` or `button` whose surface is art takes a `slice` block - see "9-slice
frames" below. Any node takes `"attrs": {Name: value}`, which lands on its top
instance as attributes in the model and the Luau builder.

Every `panel` and `button` expands to **the depth stack** automatically: a shadow
offset down in a darker, hue-shifted-toward-blue colour, a face with a top-lit
`UIGradient` at rotation -90, and a dark outer `UIStroke` of identical thickness
everywhere. That stack is the whole difference between flat and professional in
both community guides, and it is not a per-element decision.

The guides' **inset bright highlight FRAME is OFF by default**. Drawn as an
inset frame, it read as a second border with a visible gap; on cream panels it
looked like white lines drawn on everything. `highlight: true` still turns that
frame on. The flush native version is `"rim"` (below), which is what cartoony and
stud-style UI actually draws.

### 2b. Native modifiers (Roblox 2025-26): rim, well, glow, text shadow, corners

Seven spec keys, each rendered in the PNG AND emitted in the model in the same change.
All were checked in a Studio render (2026-12-03) and are byte-for-byte absent from
any spec that does not use them. The facts and sources are in `ui-recipes.md`
section 11.

| key | on | emits | use it for |
|---|---|---|---|
| `"rim": true` or `{thickness, colour, lighten}` | panel, button, frame | a second `UIStroke` "Rim", `BorderStrokePosition = Inner`, a lighter tint of the face (default +30% value, 3px) | the bright inner edge every cartoony and stud face has |
| `"well": true` or `{blur, offset, colour, alpha}` | panel, button, frame | `UIShadow` "Well", `Inset = true` (default blur 8, offset 4, black, 0.45) | slots, bars and readouts sunk into the panel |
| `"glow": true` or `{type: "elliptical"\|"radial", centre, scale}` | panel, button, frame | the face `UIGradient` with `Type = Elliptical`/`Radial`: light colour at the centre, dark at the edge | slot backgrounds lit from behind the item, spotlight cards |
| `"textShadow": true` or `{offset: [x, y], blur, colour, alpha}` | label, button caption | `UIShadow` "TextShadow", `Mode = Text` (default offset [0, 3], blur 0, black) | the hard drop shadow under titles and button text |
| `"corners": [TL, TR, BR, BL]` (px) | panel, button, frame | `UICorner.TopLeftRadius` etc. (the shadow's corners grow by the stroke) | tab headers, one-sided callouts, speech bubbles |
| `"outlineColour": "#hex"` | panel, button, frame | the element's own outer `UIStroke` colour (its solid shadow keeps the theme outline) | a window edged in its own header colour instead of black |
| `"textStrokeColour": "#hex"` | label, button caption | that text's own stroke colour (the Contextual `UIStroke`), else the theme's `textOutline` | text stroked in its surface's hue darkened (a deep purple on purple, navy on blue), as many popular games do |

**Motif patterns.** Instead of generic dots, a surface can print the game's OWN motif
faintly (a mascot head or a paw print). `patterns.py motif` makes that tile from any of
your game's icons or renders, and any `pattern_<name>.png` beside the icons works as
`{"pattern": {"name": "<name>", ...}}` in the PNG and the model:

```bash
python scripts/patterns.py motif --from <render_or_icon.png> --name mascot --out <icons dir> --scale 0.4 --turn 16
```

Upload it with the icons. Opacity 0.04-0.08 on a body, 0.06-0.10 on a card.

**Preview fix (2026-12-03).** The PNG used to squeeze every icon into a `min(w, h)` square,
which squashed non-square art (a 2.4:1 banner drew as a square) while Studio's
`ScaleType.Fit` kept its shape. It now fits keeping aspect, as Studio does. Wide or tall art
in older mockups looked smaller than it really was.

**Rojo**: 7.4.1 and 7.6.1 REFUSE a `.model.json` that uses any of these
("Unknown property UIShadow.Transparency"); measured 2026-12-03. `ui_build.py`
prints a WARNING naming the features. Use the `.lua` builder, or upgrade to Rojo
7.7.1+. That is your call: the Studio plugin must match the server.

**Glow needs value range.** If the palette's light and dark of a colour are close,
`glow` is invisible (measured on a real rebuild); keep the pair at least ~35% apart
in value.

**Unverified**: whether a `Mode = Text` shadow follows the text STROKE or only the
glyphs. The PNG assumes the stroke. The Studio render of a stroked label looked
consistent with that, but no pixel comparison was made.

### 2c. Your game's own models as UI art (no upload)

Shop cards, index tiles and banners read best with the game's own rendered models in
them rather than generic icons. Two routes, both general:

- **Live ViewportFrames (default).** A spec frame with `"frameClass": "ViewportFrame"`
  and `"attrs": {"ViewModel": "ReplicatedStorage.<path>", "ViewPose": "cheer", ...}`.
  Install `references/ViewportArt.client.lua` beside the UI: it clones the model, poses
  it with forward kinematics from the joints, frames it by its bounding box and can spin
  it (`ViewSpin`). The attributes are listed at the top of that file. No upload, and the
  model is always the current one. A `previewOnly` child (a photo) stands in for the 3D
  content in the PNG mockup.
- **Photos, for what a ViewportFrame cannot show.** A ViewportFrame renders no particles,
  beams, trails or neon bloom, so a flaming meteor or an aura needs a photo:
  - `scripts/studio_photo.py plan.json --out <dir>` writes `photo_setup.luau` and
    `photo_cleanup.luau` (the plan format is in the script's docstring).
  - Run the setup in Studio (ask before touching a place), then `screen_capture` each
    subject at the camera the setup returns, ONE AT A TIME (parallel captures time out).
    Then run the cleanup.
  - `scripts/photo_cutout.py <capture> --out art.png` keys the green backdrop and adds a
    sticker outline; `--halo` adds a heat glow, `--silhouette` + `--mark ?` makes a locked
    or mystery version.
  - A plan's `dressLuau` runs your own dress code on the clone before posing. Welded
    accessories follow their body part.

**Show a page in Studio with no upload:** `scripts/studio_preview.py page <spec> --icons <dir> --tag <x>`
copies the art into every running Studio version's content folder and packs the builder into a
transport PNG; it prints the loader for `execute_luau`. `studio_preview.py run <script.luau> --tag <y>`
runs any long Luau the same way (for example `references/ViewportArt.client.lua` in edit mode, which
builds the frames in StarterGui). Capture, then Destroy the ScreenGui, re-enable any HUD you hid, and
run `studio_preview.py clean --tag <x>`.

### 3. Into Studio

Paste `Page.lua` into `execute_luau`, then `screen_capture` (official Studio MCP names;
`inspect_instance` reads a property back, `upload_image` / `store_image` put a PNG on
Roblox, `search_asset` finds one). A `ScreenGui` under `StarterGui` renders live in the
viewport, so the UI is checkable in EDIT mode with no playtest: drive the real controller
into it and screenshot. Clear the injected instances afterwards so the saved place carries
no drift.

Icons still need real asset IDs. `to_instances` emits
`rbxassetid://ICON_<NAME>` placeholders - upload with `roblox-3d-model`'s
`upload_asset.py` as **assetType Image, never Decal** (a Decal wraps an image and
has a different id; assigning it renders nothing, with no error), then
substitute.

---

### 4. Responsiveness

Pages are authored at a **reference resolution in offset** - which is how the
guides build, and what keeps a design predictable - and mapped to the player's
viewport by **one `UIScale` on the CanvasFrame**, driven by
`references/UIController.client.lua` from `ViewportSize`.

There is deliberately **no floor** on that scale. A floor of 0.60 was tried and
was the wrong lever: it made the page render at 768x432 on a 640x360 phone, so it
stopped FITTING, which is worse than being small.

Touch targets are protected at the source instead. 44pt on a 640x360 phone means
**88px at a 1280x720 reference**, so `ui_kit.TOUCH_H` is 88 and every interactive
control is sized from it. That is what "mobile first" actually costs, and it is
why the shop TILE is the button rather than a small pill inside it.

`verify_ui.py` evaluates every page at real viewports, applies the scale, and fails
anything under the minimum with the exact px it needs. Run it before believing a page
works anywhere but your monitor. Which viewports depends on the spec's `"orientation"`:

| orientation | devices |
|---|---|
| `landscape` (default) | 640x360, 896x414, 1024x768, 1920x1080 |
| `portrait` | 360x640, 414x896, 768x1024 |
| `sensor` | all seven |

**PORTRAIT IS ROBLOX'S DEFAULT, NOT AN EDGE CASE.** `StarterGui.ScreenOrientation`
defaults to `Sensor` (StarterGui reference, read 2026-12-02), so a phone held upright
shows the game in portrait unless the game locks it. A 1280x720 landscape page on a
360x640 phone scales to 0.28: every 88px button is 25pt. Measured 2026-12-02 with
`--orientation sensor` over 128 specs from 15 projects: **72 of the 78 that pass today
fail in portrait** (`text_fit` 71, `touch_target` 45). So `UIController.client.lua` now
LOCKS `PlayerGui.ScreenOrientation` to `LandscapeSensor` unless some page declares
`"orientation": "portrait"` or `"sensor"` (emitted as the ScreenGui attribute
`Orientation`), which keeps the checker's assumption true on the device. A page that
really allows portrait must be authored for it (a portrait `resolution` such as
`[720, 1280]`, or its own portrait spec) and declare it.

### 5. Gamepad and console

Every page must be usable with a controller alone, and `UIController.client.lua` does the
work from attributes (rules from gamedev-skills `game-ui-ux` / `input-systems`, Apache-2.0,
mapped onto the GuiService API):

- **A page that opens with a gamepad as the last input selects its first control**
  (`GuiService:Select` on the page's CanvasFrame, lowest `SelectionOrder`), and is never left
  with nothing selected: if `SelectedObject` drops to nil while a page is open, it re-selects.
- **Focus is trapped in the open page** (`SelectionGroup` + `SelectionBehavior*` = `Stop`), so
  the D-pad cannot wander onto the HUD underneath.
- **ButtonB closes the top page**, bound at high priority only while a page is open (so B
  stays free for the game), alongside Escape.
- **A HUD button reaches its page from the controller** with `"gamepad": "ButtonY"` in the
  spec (emitted as `GamepadKey`). A HUD button without one is a page a console player can
  never open. Two buttons claiming one key warn.
- **Explicit neighbours** where the engine's geometric guess is wrong:
  `"next": {"down": "BuyButton", "right": "CloseButton"}` (emitted as `NextDown` etc., resolved
  by element NAME within the page). A typo warns rather than failing silently.
- **Gaining selection plays the hover motion**, so the focused control is visible.

- **When the selected button hides, the engine hands the selection to the NEAREST selectable
  button anywhere on screen, HUD included** (measured in Studio: after a menu's main button hid,
  the selection sat on a HUD button, where it would swallow A and the D-pad in play; a page opened
  over the menu came up on the grid cell nearest the old button). So: when a page comes to the top,
  always select ITS first control (do not keep a selection just because it is inside the page), and
  with no page open set `SelectedObject = nil`. Gameplay pad bindings should stand down only while
  the selection is inside an open page.
- **Touch buttons never live in the scaled design canvas.** Placed at "right edge - 628" in a
  1280 x 720 canvas, a 2 x 6 block of buttons landed in the MIDDLE of a phone screen beside the
  crosshair, at 35 pt a button, with the ammo panel over the jump spot. Put them in their own ScreenGui
  and lay them out in screen points from its AbsoluteSize, around Roblox's jump button (70 pt at
  w-95, h-90 when the short side is 500 or less, else 120 pt at w-180, h-160): fire above-left of jump,
  the frequent actions ringing it, 44 pt minimum. Reuse HUD pieces as tap targets (an ability bar that
  already shows cooldowns) instead of duplicating them, and keep the layout in a pure module with an
  overlap spec over real phone and tablet sizes. Also: Android can report KeyboardEnabled and mouse
  input, so start a touch screen in touch hints and switch only on a real key press.

Selection works on buttons only (`TextButton`/`ImageButton` are `Selectable`; labels and
frames are not). Use steppers, not drag sliders: a drag slider cannot be operated with a
D-pad. **Untested on a real controller in Studio** (2026-12-02): the code passes luau-lsp
strict, selene and stylua, but the open-select-trap-back loop has not been played with a pad.

### 6. The settings page

```bash
python scripts/settings_page.py --out specs/settings.json        # two columns, six rows
python scripts/ui_build.py specs/settings.json --out mockups --icons icons --png --model --luau
python scripts/verify_ui.py specs/settings.json --icons icons     # gates itself pseudo-localised
```

Camera shake, reduce flashing, text size | music, sound effects, menu sounds, as steppers and
a toggle (`ui_kit.setting_stepper` / `setting_toggle` / `settings_page` to change the rows).
Install `references/SettingsController.client.lua` beside `UIController` (as
`.client.luau` in a Rojo tree, which is what `verify_labels.py` scans). **The contract other
code reads is Player attributes**, never the page:

| attribute | type | meaning |
|---|---|---|
| `SettingShake` | number 0..1 | camera shake multiplier, 0 = off (roblox-code's Juice reads it) |
| `SettingReducedFlash` | bool | no full-screen flashes, partial flicker (Juice, and any lighting system you use) |
| `SettingTextScale` | number 1..1.3 | multiplies every `UITextSizeConstraint.MaxTextSize` |
| `SettingMusic`, `SettingSFX`, `SettingUI` (+ `SettingAmbience`, `SettingVoice`) | number 0..1 | passed to roblox-sfx's `Sfx.setVolume(group, v)` when an `Sfx` module is in ReplicatedStorage |

`ReducedFlash` (the older name some lighting and weather systems read) is mirrored from
`SettingReducedFlash`. First-run defaults come from the player's Roblox settings
(`GuiService.ReducedMotionEnabled` turns shake off and reduced flash on;
`PreferredTextSize` sets the text scale) and the Sfx mix. Persisting is the game's job: if
`ReplicatedStorage.SaveSettings` is a RemoteEvent, changes are sent to it (debounced 2 s); the
server saves them and restores the same attributes on join. A settings page with rows 100 tall
fails `drawn_inset`; these rows are 128 for exactly that reason.

### 7. Localization

Read `references/localization.md` before a page goes to translation: what Roblox's automatic
translation captures and what it cannot, what must never be translated (`"noLocalize": true`
emits `AutoLocalize = false`), keys with parameters instead of string concatenation, RTL and
emoji. Gate with `verify_ui.py --pseudo-loc` (+40% length, accented glyphs; failures are
`loc_fit`), or `"pseudoLoc": true` on a spec. Over 128 specs, 45 of the 78 that pass today
fail at +40%, nearly all on the 11pt floor, so it is opt-in for old pages.

---

## Layout hygiene: the three things a human notices in one second

These are the complaints a player makes about a UI that passed every other check
on this list, and they are now enforced by `verify_ui.py` rather than left to
taste. They are measured on the RESOLVED rectangles at the reference resolution,
not read off the property tree, because every one of them is a rendering fact.

**1. ELEMENTS MUST NEVER TOUCH.** Minimum 8px between siblings at the reference
resolution; an overlap is a failure, a gap under 8px is a warning. Two controls
with no space between them read as one control with a line through it, and at the
smallest supported scale a 1px gap is a 0px gap. Anything meant to sit on top of
something else - a sweep over a cooldown dial, a value over a bar - declares
itself with `"overhang": true`, so that "these overlap" always means either a bug
or a decision somebody wrote down. Checks: `sibling_overlap`, `sibling_gap`.
Gaps are measured on what is DRAWN: a Border `UIStroke` draws 4px outside the frame and the
depth stack adds a 5px shadow, so an 8px visible gap needs 21px of layout gap vertically
and 16px horizontally, in every `UIListLayout` of panels too (rows touched twice in one
real build before this was measured). A text outline must be `ApplyStrokeMode = Contextual`;
Border strokes the label's rectangle and puts the text in a dark box the PNG never shows.
Gate: `scripts/verify_text_strokes.py --ui src/ui`.

**1b. WHAT IS DRAWN STAYS INSIDE THE LINES.** Size a parent for what its child DRAWS,
not for its frame: an outside stroke on every side plus the bottom edge. A button needs
`88 + 2 x stroke + depth + 2 x 6` of row at least, so with stroke 4 and depth 6 an 88px
button needs a row of 118, and it sits a few px above the row's centre because its bottom
edge is heavier. It was corrected by hand on every game until `verify_ui` failed it (an
88px button in a 108px row stood on the row's outline). A window's close button sits inside
the window, beside a shorter header, and never across a line. Check: `drawn_inset`, a
failure, not a warning. Only `"overhang": true` opts out, and a parent's outline is not
something to overhang.

**1c. THE SCREEN BELONGS TO THE GAME.** A HUD shows what is used every few seconds and
nothing else. Screens opened now and then live behind one MORE button, a pass control
appears once it is owned, and a label repeating what a highlight already says goes. Keep
every unlock on the bottom bar, locked ones included: hiding them was rejected, because
locked goals are the reason to play on. A scrolling bar gets an arrow at each end that moves
it one slot and greys out at the end, as dragging is not obvious to everyone, and it shows
whole slots only: size the window to a whole number of them and settle a drag on the nearest
one. Any amount of game money carries the money icon: every price, popup and buy button.
Negative space is a feature: a player called a 34% HUD cluttered and overwhelming within
minutes of seeing it. `hud_cover` fails a HUD over 20%, and `hud_centre` fails anything
always visible in the middle of the screen.

**2. CENTRED IS A MEASUREMENT, NOT A PROPERTY.** An element that asks to be
centred has its rendered centre compared against its parent's, to 1.5px. The
classic Roblox bug is a `0.5` scale position with no `0.5` anchor: the element
lands **half its own size** off centre, which looks almost right, and it is
exactly the error the checker names when it sees it. Never eyeball centring off a
mockup - the mockup is drawn from the same numbers that are wrong. Check:
`off_centre`.

**3. NO BOX DRAWN AROUND A CONTROL.** A frame that exists only to position
something must be `"transparent": true`. An opaque container hugging one child -
within 6px on every side - is not a container, it is an outline nobody asked for,
and it is the box-around-a-button defect. The same
applies to a bar's track hugging its fill. If a control needs a visible border,
that is a stroke or a padded panel with a stated padding, not an accidental
wrapper. Check: `wrapper_box`.

**A note on what these checks cost.** They fire on layouts that were signed off
by eye and by every other gate, which is the point - but a warning is not a
licence to widen every gap to 8px mechanically. Read what it names, then either
fix the spacing or declare the overlap. What is not acceptable is leaving it
unexamined because the page "looks fine" in the mockup at 1280x720.

**A vertical list inside a scroller must start at the top.** Centred, it overflows above
the canvas and those rows can never be scrolled to. This once hid the first four rows of an
unlock screen while every gate passed, and only a real click found it. `ui_build.py` now
forces Top. After building a long list, read each row's `AbsolutePosition` against its frame
in play.

**Every gate green still needs real clicks.** On one finished game, real clicks found that
list, an unwired cutscene skip and a camera inside a giant model. Before calling a screen
done, click every button in play through its `instance_path` and `mouseButtonClick` and read
the result back, open every page, and read `AbsolutePosition` / `.Visible` up the parents.

**A screen built from the user's picture keeps that picture's layout.** Keep its structure,
spacing and flatness. "Make it look nicer" means one change at a time on the same layout
(borders, outline, rule lines), shown each time; never a redesign into rounded cards,
emblems, keycap badges, gradients or patterns nobody asked for.

## Iterate on `verify_ui.py`, not on the mockup

The mockup PNG is for a human and for sign-off. It is not the iteration loop:
an image is re-sent on every later tool call in the same context, so re-opening
it after each tweak is the most expensive way to ask a question the checker
already answers in text. `verify_ui.py` names the element, the number and the
rule it broke. **Fix against the text, then look at the PNG once, when the page
is done.**

This is not a licence to skip the look. The checker cannot see colour weight, or
whether a screen reads at a glance - and it is drawn from the same resolved tree as
the layout, so it agrees with the layout by construction. One honest look at the
end, at the reference resolution.

**Then on real devices, in Studio.** `verify_ui.py` checks a fixed set of sizes
headlessly and knows nothing of notches, safe areas or real touch. Once the page is
installed, load Roblox's `rbx-device-simulator-lua` skill (`get_roblox_skill`) and run the
page on a phone in portrait and landscape, a tablet and a console layout. A safe-area or
orientation fault shows up there and nowhere else. Which Roblox skill to use when:
`roblox-code/references/roblox-official-skills.md`.

## `verify_gestalt.py` - does the page GROUP the way it is meant to?

Run it beside `verify_ui.py` on every page set:

```bash
python scripts/verify_gestalt.py specs/*.json            # warnings, exit 0
python scripts/verify_gestalt.py specs/*.json --strict   # warnings fail
python scripts/verify_gestalt.py specs/shop.json --self-test
```

`verify_ui` asks "will it break on a phone". This asks whether a player will see the
groups, the buttons and the one thing to press the way you meant. Each check measures
the resolved tree (source: Wagemans et al. 2012 on Gestalt grouping):

| Check | Principle | Warns when |
|---|---|---|
| `g_proximity` | proximity | groups held together ONLY by distance (transparent frames, not cards) sit closer than 1.5x their own inner spacing |
| `g_caption` | proximity | a short caption sits between two icons/buttons at equal distance, or a section title in a list is as close to the block above as to its own |
| `g_similarity` | similarity | same-job buttons (buy, claim, close, decline) differ in colour, corner or height; buttons in one row/stack differ in shape |
| `g_colour` | similarity (meaning) | a close/decline button is green, or a buy/confirm button is red |
| `g_region` | common region | two purchase buttons share one surface (two offers read as one) |
| `g_header` | common region | a dialog window has no header band |
| `g_scrim` | figure-ground | a dialog (>=20% of the screen) has no full-screen dim behind it, inside it or beside it |
| `g_contrast` | figure-ground | text on a surface is under 3:1 contrast with no text stroke |
| `g_align` | continuity | two visible peers miss sharing an edge or centre line by 1-6px |
| `g_focal` | salience (not strictly Gestalt) | the two strongest actions in a dialog carry equal weight, so it has no focal point |

They are **warnings**. A deliberate break is recorded on the node, like `overhang`:
`"gestaltOk": ["region"]` for x1/x3/x10 tiers of one product, `["scrim"]` when a
BlurEffect does the dimming in code, `["similarity"]` for a "NEW!" tag. Role comes from
the last word of the name and short captions, or set `"role": "buy"` explicitly.
Paintable buttons skip the colour checks (code recolours them).

First sweep (83 specs across 8 games, after tuning out false alarms): 37 warnings.
Confirmed real by eye: green values on cream with no stroke in a leaderboard (1.8:1),
section titles in a shop as close to the row above as to their own row, 2px left-edge
misses between card titles and text. Limits: Gestalt predicts grouping, not fun or
conversion; the 1.5x proximity ratio is a rule of thumb, not a researched number.

## Non-negotiables

- **Scale, not Offset**, for size and position. The exception is
  `UIStroke.Thickness`, which genuinely has no scale.
- **Touch targets 44pt minimum.** Action buttons 70x70 on small screens.
- **Keep the thumbstick zone (bottom left), the jump zone (bottom right) and the
  36px top bar clear.** Put a hotbar bottom-CENTRE for exactly this reason.
- **One frame per page**, transparent, so a scripter toggles one `.Visible`.
- **`UIAspectRatioConstraint` inside grid cells**, or tiles distort.
- **Stroke thickness identical across the screen.** Mixed weights is the single
  clearest tell of beginner or generated UI.
- **Text must fit its box at a legible size**, checked by `text_fit`. Do not
  "solve" a long string by shrinking the label; widen the box or shorten the text.
- **Never hardcode a text colour.** Use `ink`, `inkSoft`, `onDark` from the theme.
  A test on a dark theme produced perfect layout with invisible item
  names because one component had a light-panel brown baked in.
- **Green price buttons, with the currency icon on them.** A convention, not a
  preference.
- **Nothing touches, everything that says it is centred is centred, and no frame
  draws a box round its child.** See "Layout hygiene" above - three checks, all
  enforced.

---

## Themes: writing your own theme file

A spec's `"theme"` is either an inline object or a path to a JSON file, resolved
relative to the spec. `references/theme.json` is the default and the template to
copy. Every value in it is read by the renderer and the emitter from the one
file, so changing it restyles the PNG and the `.model.json` together.

| Key | Meaning |
|---|---|
| `stroke` | Outer `UIStroke` thickness on panels and buttons (default theme: 5) |
| `textStroke` | Default text stroke (4); override per label, 0 for small dark text |
| `corner` | Corner radius as a scale (0.2) |
| `shadowOffset` | Pixels the depth-stack shadow sits below the face (7) |
| `outline` | Hex colour of every stroke |
| `textOutline` | Hex colour of TEXT strokes, when it should differ from `outline` (a gold-ruled panel with dark text strokes) |
| `backdrop` | Preview-only ground: one hex, or two hexes for a vertical gradient |
| `backdropImage` | Optional preview-only screenshot of your game world to judge the UI over; never emitted |
| `palette` | Named colours (`panel`, `gold`, `green`, `ink`, `onDark`, ...). Elements refer to them by name; never hardcode a text colour |
| `font`, `fontStyle` | `FredokaOne` (default, bundled), `BuilderSans`, `SourceSans`, `Merriweather`, `Montserrat`, and Roblox's own faces when Studio is installed. Only bundled or Studio fonts preview exactly; the others fall back to a system font in the PNG and Studio is truth |
| `flat` | `true` emits solid fills instead of the top-lit gradient |
| `highlight` | `true` turns the inset highlight on theme-wide |
| `motion` | Hover, press and open-style numbers, emitted as attributes and played by `references/UIController.client.lua` |

Panels take `alpha` for translucency.

**Surfaces carry a PATTERN layer, not just a gradient.** `scripts/patterns.py` draws
sheen, stripes, dots, clouds and grain (plus `motif` tiles from your own art, above); any
panel/button/frame takes `"pattern": {name, colour, opacity, tile, fade}`. Leaving it out
is why a UI built from shapes alone reads flat. Upload `pattern_*.png` with the icons. A
patterned surface moves its children into a `Content` frame so a layout never grabs the
pattern.

**Motion is data too.** A theme's `"motion"` block (hover scale/rotate/time/style,
press scale/time, page open style) is emitted as attributes and played by
`references/UIController.client.lua`. Many games open menus INSTANTLY and put the
motion on buttons and content. The PNG cannot prove motion - playtest it.

## 9-slice frames: one small image, every size

When a surface is ART (a glass card, a frame with an inner edge light, a painted
button) rather than the drawn depth stack, ship it as a 9-slice: one small source
that `ScaleType = Slice` stretches to any size while its corners stay intact.

```json
"slice": {"image": "frame_glass", "center": [22, 22, 24, 24], "scale": 1.0}
```

- Goes on an `icon` (the image itself is sliced) or a `panel`/`button` (the FACE is
  the sliced image; no shadow, gradient or stroke is drawn, in the PNG or the model,
  because the art carries them). Children, caption, motion and `opens` work as usual.
- `image` is an icon name (found in `--icons`, id from `--icon-map`, `IconName`
  attribute like any icon) or a `.png` path relative to the spec.
- `center` IS `Rect.new(x0, y0, x1, y1)`: the centre region's min and max corners
  in SOURCE pixels. Not insets. A 40px source with 19px corners is `[19, 19, 21, 21]`.
- `scale` is `SliceScale`. The node's `colour` is the `ImageColor3` tint (default
  white, the art untouched) and `alpha` its `ImageTransparency`.
- Emitted as `ScaleType` `"Slice"` + `SliceCenter` `{"Rect": [[x0, y0], [x1, y1]]}`
  + `SliceScale` in the .model.json (Rojo 7.4.1 builds it to a `Rect2D`), and
  `Enum.ScaleType.Slice`, `Rect.new(...)` in the Luau builder (ran clean under
  Lune's Roblox library). The PNG draws it with `ui_build.nine_slice()`.

**Make the source with `scripts/nineslice.py`, not an image model.** It draws WHITE
(tintable) frames with known insets and prints the `slice` block to paste:

```bash
python scripts/nineslice.py gen --style panel     --radius 14 --border 3 --out icons/frame_panel.png
python scripts/nineslice.py gen --style edgelight --radius 16 --border 3 --light 2 --out icons/frame_edgelight.png
python scripts/nineslice.py gen --style glass     --radius 18 --border 2 --out icons/frame_glass.png
python scripts/nineslice.py check icons/frame_glass.png --center 22 22 24 24 --element 300 200
python scripts/nineslice.py selftest
```

Each corner cell is radius + border + line + 2px of antialiasing, transparent pixels
are white at alpha 0 (no dark fringe when sampled), and the generator refuses to
write a source its own strip check fails. Upload them with the icons.
`references/nineslice-example.json` builds a panel and a button from these at two
sizes each.

**Two traps, both from a creator's build:**

1. **A DARK STRIP DOWN ONE SIDE.** The slice line sat inside the rounded corner or
   the border, so an edge or centre cell held a column of border pixels. Stretching
   does not blur a column, it WIDENS it into a band the length of the panel. Nothing
   in an edge cell may vary along the axis it stretches on, and nothing in the
   centre may vary at all. Keep the art flat and put a gradient in a `UIGradient`.
2. **FRAMES SIZED TO THE PICTURE.** An image model hands back 1024px art and the
   panel gets sized to fit it. Slicing turns that round: the art is tiny and the
   LAYOUT decides the size. And an element smaller than its two corners x
   `SliceScale` cannot be drawn: Roblox crops slices rather than squashing them.

`verify_ui.py` gates all of it on every sliced node: `slice_bounds` (centre outside
the source), `slice_center` (zero or negative centre, the insets-not-Rect mistake),
`slice_small` (element under its corners) and `slice_strip` (a cell that varies
along its stretch axis by more than 8/255, premultiplied). `--self-test` sabotages
each one, and checks that a correct sliced panel trips none.

**What the docs say (read 2026-12-01).** Roblox Creator Docs, "9-slice design"
(create.roblox.com/docs/ui/9-slice): corners are not scaled, top/bottom edges scale
horizontally, left/right edges vertically, the centre both ways; the Studio editor's
offsets "are different from the UI object's SliceCenter property values". ImageLabel
reference: `SliceCenter` is a `Rect` that "sets the slice boundaries"; `SliceScale`
"Scales the 9-slice edges by the specified ratio", default 1.0; `ImageColor3` white
means no colourisation; `ScaleType.Slice` is enum value 1. Rojo v7 property docs:
`Rect` has no implicit form, only `{"Rect": [[minX, minY], [maxX, maxY]]}`.

**What the docs do NOT say, so treat as unverified until a Studio render:** that
`SliceCenter` is in source pixels as min/max corners (it comes from a 2015 DevForum
tutorial, 48px image with 6px borders = `Rect(6, 6, 42, 42)`, and one later post
claims the top-left pixel is (1, 1), which would shift it by one); what an element
smaller than BOTH corners looks like (the renderer keeps each corner's outer part,
a guess, and `slice_small` fails it so it never ships); and which part of a
cropped edge is kept. The crop itself is from a reply speaking for Roblox on the
DevForum thread "Why does 9-slicing look like this?" (2022-11-28): Slice "doesn't
squash any of the 9 image sections ... it crops instead". With uniform strips the
last two cannot show, which is one more reason for the strip rule.

## References

- `references/ui-recipes.md` - the measured numbers, the depth stack, page
  composition, Roblox's 2025-26 UI features, and the sources
- `references/icons.example.json` - an example icon manifest showing the prompt
  budget and the shared style anchor
- `references/theme.json` - the default theme, the template for your own
- `references/fonts/` - Fredoka and Fredoka One, used by the renderer. These font
  files are licensed under the SIL Open Font License (OFL) and may be redistributed.
- `references/nineslice-example.json` - a sliced panel and button at two sizes
  each, from `scripts/nineslice.py` sources
- `references/UIController.client.lua` - pages, motion, gamepad focus/back, orientation lock
- `references/SettingsController.client.lua` - settings to Player attributes;
  `references/settings-example.json` is the page `scripts/settings_page.py` emits
- `references/localization.md` - automatic translation, what never to translate, RTL,
  emoji, the `--pseudo-loc` gate
- `references/ViewportArt.client.lua` - builds ViewportFrames from your game's own models at runtime
- `scripts/studio_photo.py`, `scripts/photo_cutout.py` - photograph your game's own models in Studio and cut them out
- `scripts/studio_preview.py` - show a page in Studio with local art and no upload; run any long Luau via a PNG
- `scripts/badges.py` - drawn type badges and a cycle wheel
- `scripts/ascii_sprites.py` - check and preview ASCII pixel sprites kept in a Luau data module

## The other gates

Each one exists because a defect passed every gate before it. Run the ones that fit
your project; each prints its usage with `--help`.

| Script | Catches |
|---|---|
| `verify_text_strokes.py --ui src/ui` | a text outline in Border mode (a dark box round the label in play) |
| `verify_text_gradient.py <files>.model.json` | a `UIGradient` directly on a text object (it multiplies the text colour, often to near-black) |
| `verify_text_fill.py specs/*.json` | tiny text in a big panel |
| `verify_screen_stack.py specs/*.json` | two ScreenGuis on screen together that overlap |
| `verify_name_contract.py --gui src/StarterGui --contract <name_contract.json>` | a name the client binds to that the shipped screens do not carry |
| `verify_template_children.py --ui src/ui --require ...` | a child the code looks up inside a cloned template that is not there |
| `verify_icon_wiring.py --gui src/StarterGui --bank <UiIcons.luau>` | an ImageLabel that will never get a picture |

## `verify_shown.py` - the never-shown gate

```bash
python scripts/verify_shown.py --ui src/StarterGui --client src/client
```

Everything that ships `Visible = false` must have code that shows it. On one finished game
the cooldowns and every toast and hint shipped hidden. The code wrote their text and size on
time, so `verify_labels` passed and probes read correct numbers while the player saw nothing.
Showing a child does nothing if its panel is hidden, so the panel needs the write. After any
screen is wired, read the real thing in play by walking `.Visible` up the parents, not by
reading the text. `--allow` lists what stays hidden on purpose.

## `verify_labels.py` - the dead-label gate

```bash
python scripts/verify_labels.py --ui src/ui --client src/client
```

Every label carrying the placeholder sentinel must be named by some controller,
or the build fails. This is the gate for the placeholder rule at the top of this
file, and it is proven to fail: rename one binding and it goes red.

It understands two shapes of reference - the literal (`"AmmoCount"`) and one
ASSEMBLED from a row index (`` `BankRow{i}` .. "Name" ``), because a first
version understood only the literal and reported ten WORKING labels as dead.
`--sentinel` overrides the default `<unbound>`; whatever you choose, it must be a
string the live code can never produce.
