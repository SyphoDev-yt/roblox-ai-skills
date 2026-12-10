# Input: actions, not keys

Read this before writing any controls: keyboard, mouse, gamepad, touch, rebinding, or "it works
on PC but not on phone/controller". Until 2026-12-02 controllers were scaffolded as "input,
camera, rendering" with no method and no gamepad or touch path.

Ships `snippets/InputActions.client.luau` (copy to `src/client/Controllers/InputActions.luau`,
no `.client`). Bindings live in `FeelConfig.Input.Actions` as key NAMES.

---

## The rule

Gameplay code asks "was **Attack** pressed", never "was MouseButton1 pressed". One controller
maps every device to the same actions:

```lua
local Input = Knit.GetController("InputActions")
Input.Pressed:Connect(function(action: string)
	if action == "Dodge" then self:_dodge() end
end)
if Input:TakeBuffered("Attack") then ... end   -- a press within 150 ms still counts
```

```lua
-- FeelConfig.Input.Actions
Attack = { Keys = { "MouseButton1" }, Pad = { "ButtonR2" }, Touch = true },
Dodge  = { Keys = { "Q" },            Pad = { "ButtonB" },  Touch = true },
```

**Never bind an action to right click (`MouseButton2`).** Roblox's camera
turns on right-drag, so a right-click attack fires every time the player looks around: left
click for the main action (M1), keys for the rest (e.g. Heavy E, Guard F, Dash Q).

Names, not `Enum` items, so the bindings are plain data: a spec can require the config under
Lune, and a player's rebinds save to a DataStore as strings. They are resolved at the edge.
Every action has a keyboard AND a gamepad binding, and `Touch = true` for anything a phone
player needs.

## What the controller does

| Concern | How |
|---|---|
| UI owns the press | ignores `gameProcessedEvent`, a focused TextBox, `GuiService.MenuIsOpen`, and `GuiService.SelectedObject ~= nil` (gamepad is navigating UI) |
| Release always lands | `InputEnded` has no processed check; a release that is dropped leaves the action stuck down |
| Cancel, not release | `CancelAll()` on respawn, window focus lost, device change, and `SetGameplayEnabled(false)` (menus, cutscenes); fires `Released` for everything held and clears the buffer |
| Buffer | `TakeBuffered(action)` is true once if pressed within `BufferSeconds` (0.15; the source suggests 0.1-0.2 for attacks and dodges) |
| Look | `ConsumeLook(dt)` returns degrees from mouse delta, right stick (radial deadzone 0.2, rescaled so it starts at 0 at the edge) or a free finger; GameCamera calls it each frame |
| Device | `UserInputService.PreferredInput` (KeyboardAndMouse / Gamepad / Touch) and its changed signal; falls back to `GetLastInputType` on a client without it |
| Touch buttons | one button per `Touch = true` action in a `ScreenGui` under PlayerGui, shown only while the device is Touch; the release is matched by the touch's InputObject, so a finger sliding off the button still releases |

Drive layout and prompts from `PreferredInput`, not from `TouchEnabled` (false on some touch
laptops; docs point to `TouchScreenEnabled`) and not from `GetLastInputType` (changes on every
input, so the UI flickers).

## Rebinding

```lua
local ok, detail = Input:Rebind("Dodge", "Keys", { "F" })   -- false, "Attack" if F is taken
Input:CaptureNext("Dodge", "Pad", function(ok, detail) ... end) -- next button pressed; Esc cancels
Input.BindingsChanged:Connect(function(exported) saveForPlayer(exported) end)
Input:Import(savedTable) -- on join; anything invalid is skipped with a warning, never an error
```

- Refused: unknown names, and Roblox's reserved keys (Escape, F9, F11, F12, Print, Slash, Tab,
  Backquote, Backspace, BackSlash, ButtonStart, ButtonSelect, LeftShift for shift lock). Tab,
  Backquote and the number keys are only free if the game disables the player list / backpack.
- A key already bound to another action is refused and the other action's name comes back, so
  the menu can offer a swap. Conflicts are checked per device only.
- Capture ignores releases; a stick must not be bindable by noise (only keys and buttons are
  captured).
- Keep an unbindable route to the pause menu (Escape / ButtonStart are reserved, so it is).
- Store keyboard bindings by KeyCode name: Roblox maps KeyCodes to QWERTY positions on other
  layouts (docs), so WASD stays where it is on AZERTY; show the label with
  `UserInputService:GetStringForKeyCode`.

## Roblox's input APIs, as of 2026-12-02

- **ContextActionService's binding methods are "planned for deprecation" and not recommended for
  new work** (its docs page); `BindActionToInputTypes` is already deprecated. The docs point new
  work at the **Input Action System** (`InputContext` > `InputAction` > `InputBinding`, touch via
  `InputBinding.UIButton`, `Pressed`/`Released`/`StateChanged`, `GetState()`). Its bindings are
  set up as instances at edit time; every `InputBinding` property is ReadWrite, but runtime
  rebinding is not documented, so it was not used here.
- The snippet uses `UserInputService` events, which are current and not deprecated, so it works
  without either system. If a game moves to the Input Action System (for example to turn on
  `Workspace.PlayerScriptsUseInputActionSystem` or Server Authority, where simulation input goes
  through it), keep this controller's API (`Pressed`, `TakeBuffered`, `ConsumeLook`, `Rebind`)
  and swap its insides.
- selene flags `Enum.KeyCode.Unknown` as deprecated (replaced with `Enum.KeyCode.None`), which
  the snippet uses to tell a key from a mouse button.
- Accessibility: offer toggle as well as hold for anything held (on touch and gamepad, hold-to-run
  should be a toggle), single-input alternatives to chords, and adjustable sensitivity
  (`FeelConfig.Input.Look`).

**Untested:** compiled and type-gated only. Needs a playtest on PC, phone and a gamepad: every
action from every device, a device switch mid-hold, a finger sliding off a button, rebinding and
rejoining with the saved table.

Ideas ported from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), input-systems, and
TabooHarmony/roblox-brain (MIT), roblox-input; API facts checked on create.roblox.com
(ContextActionService, UserInputService, Input Action System, InputBinding) 2026-12-02. No code
copied.
