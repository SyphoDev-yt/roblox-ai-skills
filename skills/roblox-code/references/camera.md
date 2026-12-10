# Gameplay camera

Read this for any camera a player plays through: follow, over-the-shoulder, lock-on, recoil,
shake, and handing the camera to a cutscene or VFX set-piece and back. Cinematic cameras are
`roblox-cutscene`; ultimate set-pieces are `roblox-vfx` kits. This file is what runs the rest of
the time, and how it gets out of their way.

Ships `snippets/GameCamera.client.luau` (copy to `src/client/Controllers/GameCamera.luau`, no
`.client`), with its maths in `JuiceMath` and every number in `FeelConfig.Camera`.

---

## One driver

**GameCamera is the only gameplay code that writes `Camera.CFrame`, `FieldOfView` or binds to
the camera render step.** Shake, FOV punch (Juice) and recoil are LAYERS it applies; nothing else
touches the camera until it has been handed over (below). Two scripts writing the camera in the
same frame is the whole class of "camera fights / snaps / drifts" bugs.

| Mode | CameraType | Who moves the base | Use |
|---|---|---|---|
| Follow | Custom | Roblox's camera (touch, gamepad, zoom, occlusion all free) | default; most games |
| Shoulder | Scriptable | GameCamera from look input | shooters, aimed abilities |
| LockOn | Scriptable | GameCamera swings toward the target | melee duels, bosses |

`Camera.CameraType = Scriptable` is what stops the default camera scripts writing the CFrame (docs).
Scriptable also means nobody updates `Camera.Focus`, which decides where lighting detail is
kept; GameCamera sets it every frame to the shoulder pivot.

## Why layers are stripped and re-applied (drift)

Roblox's camera reads `Camera.CFrame` to build its next frame. Rotate that CFrame by a shake or
recoil and the stock camera starts next frame from the shaken view: the offset accumulates into
the aim. roblox-brain measured it: +-4 degree kicks left 1.7-17.8 degrees of pitch and yaw drift
after a few bursts; translation-only shake did not drift. So GameCamera is one driver in two
halves around the stock camera (Camera priority 200):

```
BindToRenderStep("GameCamera.Strip", Camera - 1)   undo last frame's offset, if nobody wrote since
  -- Roblox's camera runs at 200 from a clean CFrame
BindToRenderStep("GameCamera.Apply", Camera + 1)   base (scripted modes) * recoil * layers; FOV
```

- **"If nobody wrote since"**: it compares the camera with the value read back right after its
  own write (CFrame and FOV are stored at float precision, so the double that was written is not
  what reads back). A foreign write is never "undone".
- **Recoil returns exactly.** `GameCamera:Recoil(pitch, yaw)` adds to an offset that decays with
  `JuiceMath.recoilStep` and snaps to 0 below an epsilon; it is never added to the aim. The spec
  proves the residual is exactly 0 at 30 and 144 fps. A weapon whose aim should climb and STAY
  must move the aim on purpose; that is a design decision, not a side effect.
- **Frame-rate independent smoothing** everywhere: `lerp(a, b, JuiceMath.expAlpha(rate, dt))`,
  never `lerp(a, b, 0.1)` (the source measured the fixed factor trailing 90 px at 30 fps and 19 px
  at 144 fps for the same target).
- `RenderStepped` is superseded by `PreRender` (docs); priority-ordered work around the camera
  needs `BindToRenderStep`, whose lower numbers run first and whose ties run in random order.

## Shoulder

- Yaw and pitch are GameCamera's own state, fed by `InputActions:ConsumeLook(dt)` (mouse, right
  stick with a radial deadzone, or a free finger on touch), pitch clamped -70..45.
- Arm: `(Right 1.75, Up 0.6, Back 7)` from a pivot 1.5 studs above the root. A `Spherecast`
  (radius 0.4, character excluded) pulls the camera in AT ONCE when something is in the way and
  eases it back out at `ZoomReturnRate`, so it never clips into a wall and never pops.
- The character faces the camera yaw (AutoRotate off, root yaw set), shift-lock style. The
  mouse is held at the centre only on `KeyboardAndMouse` and only while no menu has called
  `SetCursorFree(true)`.
- Entering from Follow starts at the stock camera's current look: no snap.

## Lock-on

- `ToggleLockOn()` (bound to the `LockOn` action) picks from models tagged `LockOn` plus other
  players' characters: inside a 35 degree cone of the crosshair and 80 studs, scored mostly by
  angle (`JuiceMath.pickLockTarget`). Picking the nearest instead locks onto whatever is behind
  you.
- The camera swings toward the target with `expAlpha(TurnRate)` along the SHORTEST way round
  (no 350 degree spin across the -180/180 seam), pitch eased to -12.
- It breaks by itself, back to the mode it came from: target removed or dead, beyond 100 studs,
  or out of line of sight for more than 1 s; and on respawn.

## Hand-off with cutscene and VFX cameras

```lua
local release = GameCamera:Suspend("Cutscene") -- strips offsets now, stops writing
-- ... the cutscene owns the camera (Scriptable, its own CFrame and FOV) ...
release() -- resumes when the LAST owner releases; FOV back to BaseFov; Follow re-subjects
```

- Code that cannot reach Knit (a roblox-vfx Studio kit, a cutscene engine LocalScript) uses the
  attribute instead: `LocalPlayer:SetAttribute("CameraOwner", "vfx")` takes it, setting it to
  `nil` or `""` gives it back. Wire this into a kit's camera actions before an ultimate plays its
  FOV punch, focus lines or cuts; otherwise the kit's driver and GameCamera both write the camera.
- In Follow mode, GameCamera also suspends itself when something else switches `CameraType` away
  from Custom, and resumes when it returns. (It compares with the type the mode expects rather
  than a "we are setting it" flag: with deferred signals the event arrives after any flag reset.)
  In a scripted mode it cannot see a foreign writer, so use `Suspend` or the attribute.
- On resume, Follow sets `CameraSubject` to the CURRENT character's Humanoid, never one saved
  before (a respawn during a cutscene would otherwise follow a dead body).
- Look input keeps draining while suspended, so a cutscene does not bank a big turn.

## Things that will catch you

- `Camera.CameraSubject` cannot be set to nil; the set reverts (docs).
- `Camera.FieldOfView` is clamped 1..120 (docs); GameCamera records the delta it really applied.
- `GetMouseLocation()` ignores the top-bar inset, so aim rays from it use `ViewportPointToRay`;
  `InputObject.Position` includes the inset and pairs with `ScreenPointToRay` (roblox-brain).
  In Shoulder and LockOn, aim from the viewport centre instead.
- Do not make shift lock the only way to aim: players can turn mouse lock off in their settings.
- `StarterPlayer.DevCameraOcclusionMode` is per place, not per player.

**Untested:** compiled and type-gated only. Feel (arm length, turn rate, the root-yaw write on a
moving character) needs a playtest on PC, phone and gamepad, including walking the shoulder
camera into walls and a respawn during lock-on.

Ideas ported from TabooHarmony/roblox-brain (MIT), roblox-camera, and
gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), camera-systems; API facts checked on
create.roblox.com (Camera, RunService) 2026-12-02. No code copied.
