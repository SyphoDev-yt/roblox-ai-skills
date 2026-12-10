# Game feel in gameplay code

Read this for hit-stop, screen shake, FOV punch, hit flashes and knockback in a PLAYABLE game -
not a cutscene or a showcase. Until 2026-12-02 these existed only in `roblox-cutscene` and the
roblox-vfx showcase kits; gameplay got none, and no shake or flash could be turned off.

Juice is display. The server decides that a hit landed, how hard and which way it pushes; the
client makes it feel like that (standing rule 4: every effect fails inert).

---

## Where it lives

```
src/shared/Core/JuiceMath.luau             <- snippets/JuiceMath.luau (pure; also camera maths)
tests/JuiceMath.spec.luau                  <- snippets/JuiceMath.spec.luau
src/shared/Config/FeelConfig.luau          <- snippets/FeelConfig.luau (every number below)
src/client/Controllers/Juice.luau          <- snippets/Juice.client.luau
src/client/Controllers/GameCamera.luau     <- snippets/GameCamera.client.luau (camera.md)
src/client/Controllers/InputActions.luau   <- snippets/InputActions.client.luau (input.md)
src/shared/Net.luau                        + "Impulse" (server -> ONE client), "HitConfirm"
```

**Drop `.client` when copying a controller.** Rojo turns `X.client.luau` into a LocalScript, and
`Knit.AddControllers` only loads ModuleScripts, so the controller would silently never start.
The contents copy unchanged. All of the above, plus `CombatService` from `combat-timing.md`,
passed every gate in a fresh scaffold on 2026-12-02 (26 tests, type gate green, 9 advisory Knit
union warnings). Juice needs GameCamera (it shakes through it); both need InputActions for
look input and the lock-on key.

---

## One call per hit: tiers

`Juice:Impact(tier, { attackerModel, victimModel })`. The tier sets everything:

| Tier | Trauma | Hit-stop | FOV punch | Flash | Use |
|---|---|---|---|---|---|
| Light | 0.15 | none | - | - | chip damage, blocked hits, footsteps of a big enemy |
| Medium | 0.4 | 65 ms | - | - | M1s, jab, cross |
| Heavy | 0.8 | 120 ms | +6 deg | yes | finisher, slam, ultimate hit |

Hit-stop numbers are the house ones from `roblox-animation/references/r6-force.md` (a string
builds from a 60-75 ms jab to a 120 ms finisher). The spec fails if a tier leaves 60-150 ms:
longer reads as lag, not impact. Fire **one Impact per landed hit**, not per body part touched.

---

## Hit-stop that survives overlapping hits

Roblox has no global time scale, so hit-stop is **`AnimationTrack:AdjustSpeed(0)`** on the
playing tracks of the attacker and the victim, then the saved speed back. Physics keeps running;
for a 65-120 ms freeze nobody sees that.

Two hits 30 ms apart is the normal case in a combo, and the naive version breaks in two ways:

1. **Saving speed on every hit.** The second hit saves the speed the first hit set: 0. When it
   restores, the character stays frozen for the rest of the life. `Juice` saves each track's
   speed ONCE, when it is first frozen.
2. **Each hit restoring on its own timer.** The short hit's timer unfreezes the long hit early.
   `JuiceMath.hitStopRequest` extends one freeze to whichever end is later, never shorter, capped
   at `MaxChain` (0.2 s) from the start of the chain so a flurry cannot freeze the game; a
   generation counter makes only the newest timer restore.

The spec runs the source's own check: hits 30 ms apart end after the longer one.

Who plays it: the **attacker** plays the Impact the moment its own hit check fires (it cannot
wait a round trip for the server; 120 ms of freeze arriving 100 ms late feels like lag). The
**victim and onlookers** play it from `HitConfirm`:

```lua
-- in the client's combat controller (KnitStart)
Net.client("HitConfirm").OnClientEvent:Connect(function(attacker: unknown, target: unknown, tier: unknown)
	if typeof(attacker) ~= "Instance" or typeof(target) ~= "Instance" or typeof(tier) ~= "string" then
		return
	end
	if attacker == Players.LocalPlayer.Character then
		return -- already played on our own claim
	end
	Juice:Impact(tier, { attacker :: Model, target :: Model })
end)
```

**Uncertain (not playtested):** freezing ANOTHER player's character means adjusting tracks that
replicated from their client. The adjust is local; whether replication overwrites it mid-freeze
was not measured. The local character's own freeze is the one that matters most.

The server must count the freeze too, or its windows run ahead of the paused animation: see
`combat-timing.md` (`CombatWindows.addFreeze`).

---

## Trauma shake

- A hit ADDS trauma (0..1, clamped). Shake amplitude is `trauma ^ 2`, so small hits barely move
  the camera and big ones dominate. Trauma decays linearly, 1.2 per real second: a full hit
  settles in under a second, and it keeps settling during hit-stop.
- The motion is smooth summed sines (`JuiceMath.shake`), never `math.random` each frame, which
  reads as jitter.
- It is ROTATION (pitch, yaw, roll in degrees; 1.6 / 1.6 / 2.5 at trauma 1), and it is applied by
  GameCamera as a layer that is removed before the stock camera reads the camera. Re-basing a
  rotation on the camera's own CFrame drifts the aim: roblox-brain measured 1.7-17.8 degrees of
  pitch drift from +-4 degree kicks. See `camera.md`.
- **Juice never writes `Camera.CFrame` or `FieldOfView`.** One camera driver, the same rule the
  roblox-vfx showcase learned (`roblox-vfx/SKILL.md`: "shake + FOV go through one camera driver
  that removes last frame's offset").

## FOV punch

`Juice:FovPunch(degrees)`: out over 40 ms, eased back over 250 ms, exactly 0 after. A punch
during a punch keeps the bigger one and never dips to 0 first. Ultimates that play a roblox-vfx
kit with its own `{"do":"fov"}` action must take the camera first (`GameCamera:Suspend`, see
`camera.md`) so the two do not fight.

## Flash

`Juice:Flash()`: a white full-screen pop, at most 3 a second (WCAG 2.3.1; `flashAllowed` drops
the rest). With flashes off it becomes a faint warm tint at 0.9 transparency, so the hit still
reads but nothing bright fills the screen.

## Knockback

The server decides knockback (direction and speed come from server-known positions, never the
client). The client APPLIES it to its own character, because the client owns its character's
physics and a server-side push is overwritten:

- Player victim: server fires `Impulse` (a velocity change, Vector3) to that player only;
  `Juice` validates it with `typeof`, caps it at `Knockback.MaxSpeed`, disables the Humanoid's
  Running state for `StunSeconds` (the restore is scheduled BEFORE the impulse - see `traps.md`,
  "A grounded Humanoid fights scripted velocity") and calls `ApplyImpulse(dv * AssemblyMass)`.
- NPC victim (server-owned): the server applies the same impulse itself.

---

## Player settings: shake and flash can be turned off

Three attributes on `LocalPlayer`, read every frame through `JuiceMath.options` (garbage is
sanitised, never an error):

| Attribute | Type | Effect |
|---|---|---|
| `SettingShake` | number 0..1 | scales shake; 0 = none (roblox-ui settings page writes it) |
| `SettingReducedFlash` | boolean | true = tint instead of flash (roblox-ui settings page writes it; roblox-cutscene, and a lighting skill if you have one, read the same name) |
| `SettingReduceMotion` | boolean | true = no shake AND no FOV punch (add a toggle for it to the settings spec if the game wants one) |

The settings menu sets them on the client; the save service restores them on join (server
attributes replicate to the client). Unset means `FeelConfig.Defaults`. Recoil is aim feedback
and is not scaled by these; a weapon that kicks hard should scale its own `Recoil` call.

---

## Symptoms

| Symptom | Cause | Fix |
|---|---|---|
| Character frozen for good after a combo | speed saved during an earlier freeze (0) | save once per freeze (Juice does) |
| Second hit's freeze ends early | each hit restores on its own timer | one extended freeze, newest timer restores |
| Camera slowly tilts after fights | shake/recoil re-based on Camera.CFrame | GameCamera strip + apply layers |
| Shake jitters instead of rolling | random offset per frame | summed sines |
| Knockback does nothing on the ground | Humanoid brakes it | disable Running with a pre-scheduled restore |
| Knockback ignored for players, works on NPCs | server pushed a client-owned character | `Impulse` to the owner |
| Seizure-risk flashing in a big fight | no rate limit | `flashAllowed`, 3/s |
| Shake still on with the setting off | effect bypassed the options | every effect reads `Juice:Options()` |

**Untested:** none of this has run in a live playtest. The pure maths is proven (spec); the
controllers compile and pass the type gate. Whether the freeze, shake and knockback FEEL right
needs a human playtest per game, at 1.0x and slowed down, like the r6-force review.

Where this differs from the source: Godot's global time scale becomes per-track `AdjustSpeed`;
the shake goes through the one camera driver; knockback is server-decided and owner-applied.

Ideas ported from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), game-feel, and
TabooHarmony/roblox-brain (MIT), roblox-camera; no code copied. 2026-12-02.
