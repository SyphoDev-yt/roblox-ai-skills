---
name: roblox-texture-gen
description: "Texture or reskin Roblox meshes and parts with the OFFICIAL Roblox Studio MCP - generate_texture re-textures a MeshPart or Model in place from a prompt (camo, gold plated, rust, carbon fibre...), generate_material makes a tileable MaterialVariant for BaseParts, and upload_image uploads your own PNG (it must come back as an Image id: a Decal id silently does nothing on TextureID). Use whenever the user wants to texture, skin, retexture or reskin a Roblox model, mesh, gun, weapon, tool or part, wants an AI texture or material in a Roblox context, or wants the Studio texture workflow automated. Needs Roblox Studio open with the official Studio MCP connected (list_roblox_studios returns it); if not, say so plainly instead of guessing. For hand-painted textures fitted to a model's own UVs, use a UV-painting skill if you have one."
---

# Roblox Texture Gen (built on the official Studio MCP)

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

> **Status: written from the official tool schemas, not yet run end to end.**
> An older version of this skill was broken four ways, and each is now a rule
> below: it called a third-party `robloxstudio-mcp` whose tools may not exist on
> your machine; it uploaded a **Decal** into `TextureID`, which silently does
> nothing; it put the framing words at the END of the prompt, where they must come
> FIRST; and it relied on anonymous Pollinations, which now serves only `sana`
> whatever model you ask for. On your first real run, record what each tool
> actually returned in the "Measured" table at the bottom.

## Which route

| The user wants | Route | Tool |
|---|---|---|
| A MeshPart or Model reskinned ("make the gun gold", "rusty barrel") | **A** | `generate_texture` |
| A tileable surface on ordinary Parts (camo panels, rusty plates, a floor) | **B** | `generate_material` |
| An image we already have (logo, swatch, a uv-paint map) on a mesh | **C** | `upload_image` |
| A texture hand-painted to the model's own UVs, "like this picture" | - | a UV-painting skill, if you have one (not this skill) |

`store_image` is **not an upload**. It turns a local PNG/JPG (max 5 MB) into an
`IMAGEID_<id>` URI that only other MCP tools accept (for example a style
reference for `generate_texture`'s `hintImage`). It never yields an
`rbxassetid`.

## 0. Load the tools and find the Studio

The Studio MCP tools are deferred. Load them in one call:

```
ToolSearch: "select:mcp__Roblox_Studio__list_roblox_studios,mcp__Roblox_Studio__inspect_instance,mcp__Roblox_Studio__generate_texture,mcp__Roblox_Studio__generate_material,mcp__Roblox_Studio__upload_image,mcp__Roblox_Studio__store_image,mcp__Roblox_Studio__execute_luau,mcp__Roblox_Studio__screen_capture,mcp__Roblox_Studio__wait_job_finished"
```

Then call `list_roblox_studios`. That is the health check: it returns each open
Studio with an `id` (every later call needs it as `studio_id`), its name, place
and `mode`. If it returns nothing, **stop and tell the user**: Studio is not open
or the Studio MCP is not connected. If several are open, pick by name and confirm
with the user before changing their game. Never fabricate a result.

## 1. Pin down style and target

- **Style**: "digital camo", "brushed gold plate", "carbon fibre weave",
  "battle-worn rust". Ask if it is vague; a texture is tedious to undo.
- **Target**: confirm the exact path exists and what it is with
  `inspect_instance(path=..., studio_id=...)` before generating anything. The
  class decides the route: MeshPart or Model -> A, BasePart -> B, a MeshPart
  that needs a specific image -> C. Check for an existing `SurfaceAppearance`
  child: it overrides `TextureID`, so writing `TextureID` under one changes
  nothing visible.

**Prompt rule (measured on map textures): framing FIRST, and describe the
surface, never an object.** "weathered castle stone wall, seamless tileable
texture" came back as a picture of a castle; four of six first-pass textures
were unusable. `seamless tiling material swatch, macro surface, flat
orthographic, no objects, no scene: <material>` produced six usable ones. For
route A the tool already knows the object, so the prompt is just the surface
("brushed gold plate with light scratches"); do not restate the object.

## Route A: `generate_texture` (MeshPart or Model, in place)

```
generate_texture(studio_id=..., instance_path="Workspace.GunModel",
                 textPrompt="brushed gold plate, light edge wear", model="Fast")
```

- **It replaces the source in place.** Before calling it, keep a copy:
  `execute_luau` cloning the target into `ServerStorage.TextureGenBackup`.
- `model`: `Fast` (default) or `Quality` (research preview; slower, varies).
- `hintImage`: optional style reference, from `store_image(filePath=...)`.
  With a hint image, `textPrompt` may be empty.
- No upload step and no asset-id plumbing: the tool writes the result itself.

## Route B: `generate_material` (BaseParts, tileable)

```
generate_material(studio_id=..., baseMaterial="CorrodedMetal",
                  materialDescription="flaking orange rust over dark steel, fine pitting",
                  materialId="RustPlate", materialPattern="Organic", async=false)
```

It returns a `BaseMaterial` and a MaterialVariant `Name`. Both must be set, or
the variant does not show:

```lua
for _, p in workspace.Bunker:GetDescendants() do
    if p:IsA("BasePart") then
        p.Material = Enum.Material.CorrodedMetal   -- the returned BaseMaterial
        p.MaterialVariant = "RustPlate"            -- the returned Name
    end
end
```

`materialPattern`: `Regular` for man-made repeats (plates, tiles, camo),
`Organic` for natural surfaces. Several at once: pass `async=true` and collect
with `wait_job_finished`.

## Route C: `upload_image` (an image you already have)

1. Make the image. For a swatch, use roblox-3d-model's FLUX backend with the
   framing first and the wrapper off:
   `python <skills folder>/roblox-3d-model/scripts/concept_image.py --raw --prompt "seamless tiling material swatch, macro surface, flat orthographic, no objects, no scene: <material>" --out <scratch>/swatch.png`.
   Do not use anonymous Pollinations (it now serves `sana` only, whatever model you ask for).
   **Show the image to the user before uploading.**
2. `upload_image` takes **http URLs**, not file paths (its own example is
   `http://localhost/image.png`). Serve the folder locally, e.g. run
   `python -m http.server 8765` in the image folder as a background command, then
   `upload_image(studio_id=..., imagePaths=["http://localhost:8765/swatch.png"])`.
   It returns `{url: "rbxassetid://..."}`. Stop the server afterwards.
   **Uploading publishes an asset under the user's account and goes through
   moderation: get the user's go-ahead first.**
3. Apply: `MeshPart.TextureID = "rbxassetid://<id>"`, or for PBR maps a
   `SurfaceAppearance` (ColorMap / NormalMap / RoughnessMap / MetalnessMap).
   Content properties like these can need plugin-level capability to write;
   check roblox-3d-model's traps before scripting them.
4. **The Decal trap.** A Decal asset wraps an image under a DIFFERENT id, and a
   Decal id in `TextureID` renders grey with no error anywhere (measured: a Decal
   id rendered grey, the Image id of the same PNG rendered correctly). Whether `upload_image` returns an Image id is not yet measured: if
   the mesh stays grey after moderation, fall back to roblox-3d-model's
   `upload_asset.py` (uploads as **Image**) and record the finding below.

## Verify

`screen_capture(studio_id=..., capture_id="ScreenCapture_1",
camera_position=[x,y,z], look_at_position=[x,y,z])` and look at it before saying
it is done. A successful property write does not mean it rendered: wrong
property, a SurfaceAppearance overriding TextureID, UV problems or moderation
delay all look like "nothing changed" while every call succeeded. A freshly
uploaded image can take a while to clear moderation; say so rather than
re-uploading.

- **Judge the look on a full-size capture**, at the size a player sees it, and
  beside the game's style reference if it has one. A downscaled capture is fine
  for checking that something changed, useless for judging how it looks.
- **Look for a hooked cross in every generated pattern.** Four (or three) curled
  or hooked arms round a centre is the swastika's geometry, and an AI pattern
  (camo, swirls, emblems) can produce one unasked; a peppermint swirl on a
  creature in a launched game was flagged as a ban risk. Regenerate with "no swirls, no pinwheels" if one
  appears.

## What this skill does not do

- Paint to a model's UVs from a reference picture: use a UV-painting skill if you have one.
- Manage moderation: if an upload is rejected, relay it; do not retry blindly.
- Upload without the user's go-ahead.

## Measured

| Tool | Date | What it returned | Worked? |
|---|---|---|---|
| `generate_texture` | - | not yet run | - |
| `generate_material` | - | not yet run | - |
| `upload_image` (asset type of the returned id) | - | not yet run | - |
| `store_image` -> `hintImage` | - | not yet run | - |
