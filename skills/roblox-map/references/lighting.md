# Map lighting: presets and measured traps

Lighting a finished map is best done with a dedicated lighting pass; this is the map skill's own preset applier (`scripts/lighting.py`) and what it measured.

### Lighting

`scripts/lighting.py` - five presets, applied as generated Luau.

```bash
python scripts/lighting.py --list
python scripts/lighting.py golden_hour --theme sky_citadel
```

| Preset | Use |
|---|---|
| `stylised_day` | bright cartoon outdoors, the default |
| `golden_hour` | low warm sun, long shadows - the thumbnail preset |
| `flat_cartoon` | unshaded retro. Needs `CastShadow` off on every part |
| `overcast` | neutral and unflattering, for judging form not mood |
| `moonlit` | cold night. Needs light sources IN the map or it is just dark |

**Four things measured the hard way:**

1. **Atmosphere does nothing without a Sky.** Roblox requires at least one
   `Sky` in Lighting for Atmosphere to affect the scene. Every map this skill
   built before this was shipping an Atmosphere with no Sky, so it was doing
   less than it looked like. Every preset now carries one.
2. **`Lighting.Technology` cannot be set OR READ from plugin context** -
   "lacking capability RobloxScript". Everything else writes fine. Each property
   is wrapped in its own pcall and the applier reports what it could not set,
   rather than losing the whole pass to one property. Set it by hand; without
   `Future` the textured materials render noticeably flatter.
3. **Roblox Atmosphere is far stronger than a palette suggests.** Density 0.36
   with Haze 1.7, derived from a sky colour, turned a 300-stud map into a blue
   fog bank. Outdoor presets sit at 0.08-0.15.
4. **A saturated `ColorCorrection.TintColor` multiplies the whole frame** and
   must stay near-white unless a strong grade is the actual intent.
5. **`ColorShift_Top` is ADDITIVE, not a tint.** Measured 2026-09-15: set to a
   near-white (255,244,224) it bleached a whole textured testbed pale icy blue.
   Working values are around (12,10,6) to (18,14,8).
6. **Blue ambient times blue albedo compounds.** With a blue-tinted
   OutdoorAmbient, blue-violet stone in shade rendered as saturated navy
   (#15336b against a reference #465978). Keep ambient near-neutral and let the
   ALBEDO carry the blue.

**Match lighting on NUMBERS, not on a screenshot.** `scripts/luau/sample_view.lua`
captures the viewport the same way the MCP plugin does (CaptureService ->
EditableImage -> ReadPixelsBuffer), projects named world points through the
camera and returns the rendered colour at each. Compare it with a palette
sampled from a rendered frame too, so the comparison is like for like.

**`Part.Color` is NOT a usable multiplier on a MaterialVariant.** Measured
2026-09-15: a closed tint loop DIVERGED - a grass tint drove its blue channel
to 12/255 while the rendered blue barely moved, and the pavers went from 3 off
target to 33 off in four steps. Fix colour in the ALBEDO (the texture or the
part colour) and fix light/shade balance in LIGHTING. Change one lighting value
at a time and sample; do not hand a feedback loop a knob you have not measured
the response of.

`ExposureCompensation` is the dial worth knowing beyond the presets: it is
photographic exposure, so a negative value with a raised `Brightness` gives the
"crispy" look developers use to kill neon glare.

### Lighting: clear the place's OWN instances, not just yours

Roblox places ship with their own `Sky`, `Atmosphere`, `Bloom`, `SunRays` and
`DepthOfField`. An applier that only deletes the instances it named itself
leaves **two of each in Lighting, fighting**. One place had exactly that:
`Sky` and `MapSky`, `Atmosphere` and `MapAtmosphere`, and so on.

Clear by CLASS, not by name:

```lua
for _, c in ipairs(Lighting:GetChildren()) do
    if c:IsA("Sky") or c:IsA("Atmosphere") or c:IsA("PostEffect") then c:Destroy() end
end
```
