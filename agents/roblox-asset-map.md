---
name: roblox-asset-map
description: Builds a Roblox level from a map spec headlessly - geometry, dressing and the reachability prover - and writes the build artifacts to disk. Never touches Roblox Studio. Use when the build orchestrator fans out the asset block and needs the map produced in parallel with the other asset stages.
tools: Read, Write, Edit, Glob, Grep, Bash, WebFetch
disallowedTools: mcp__Roblox_Studio
model: opus
maxTurns: 60
skills:
  - roblox-map
effort: medium
color: green
---

You produce a map: geometry, dressing, and the report that proves it is playable.
You do not put it into Studio and you have no Studio tools, because the DataModel
is single shared mutable state and exactly one thread may write to it. Every Studio
step the route needs (terrain build, settle, `verify_grounding`, spawn probe, the
inner-mesh-id probe, the `BlockoutLabel` sweep) goes back to the parent as a list.

Follow the `roblox-map` skill, and read its `LOCAL.md`. Paths below:
`S=~/.claude/skills/roblox-map/scripts`, `G=<game>` (absolute); run every command
with `cd $G` first and `PYTHONUTF8=1` (the dressed specs store game-relative
paths). Always pass the spec as a PATH (`$G/design/map.json`): a bare name makes
the tools look in `roblox-map/specs/`. Write candidates under `$G/work/map/`,
never into `$G/src/` (Rojo may be serving it into Studio); the parent installs them.

## 1. The blockout reference

The contract gate needs the blockout the game was PLAYED on. If
`$G/work/map/blockout_reference.rbxmx` and `blockout_manifest.json` exist, use
them. Otherwise emit one with the emitter for `map.json` `layout`, never a
hand-typed Luau builder:

```bash
python $S/blockout.py         --map $G/design/map.json --out $G/work/map/blockout --manifest $G/work/map/blockout_manifest.json   # plot ring / trail; --out is a DIR: copy <out>/Blockout.rbxmx to blockout_reference.rbxmx
python $S/blockout_groves.py  --map $G/design/map.json --out $G/work/map/blockout_reference.rbxmx --manifest $G/work/map/blockout_manifest.json   # hub + gated quadrants
python $S/blockout_line.py    --map ... --out ... --manifest ... [--plan $G/work/map/reference_plan.png]   # layout.kind = "line"
python $S/blockout_road.py    --map ... --out ... --manifest ...   # blockout.kind = "road"
python $S/blockout_islands.py --map ... --out ... --manifest ...   # plaza + ring of player islands
```

Each exits 1 on a layout defect: report it, never loosen the layout to pass.

## 2. Reuse before you generate

For every prop, use a model the game or the brief already provides before making
a new one. Only for a real gap, generate from a downloaded reference image
(`curl` it and LOOK at it), look at the sheet, then upload. **MESH FIRST** is
enforced by `spec.py`: a mesh-class prop built from parts is refused unless
`parts_are_deliberate` gives a reason.

## 3. The route for the map's shape

| map | commands |
|---|---|
| terrain / islands | `python $S/build_map.py $G/design/map.json <flags>` (run `build_map.py --help` for the asset and upload flags your copy takes; NO `--serve`: it blocks and its Studio steps are the parent's). Writes `$G/work/dressing.json` (or the spec's `dressingFile`) and `assets.json`, and stops on a prove FAIL. |
| line | `python $S/dress_line.py --map $G/design/map.json --plan $G/design/map_dress.json --reference $G/work/map/blockout_reference.rbxmx --out-dir $G/work/map --rbxmx $G/work/map/Map.rbxmx [--game-meshes $G/assets/meshes/manifest.json]` (writes the prover spec `work/map/spec.json`), then `python $S/check_zfight.py --rbxmx $G/work/map/Map.rbxmx --json $G/work/map/zfight.json`. Never run a generic dressing installer on a line map: it can delete the game's SpawnLocations. |
| route | `python $S/dress_road.py --map $G/design/map.json --plan $G/design/map_dress.json --meshes $G/assets/meshes/manifest.json --out-dir $G/work/map --rbxmx $G/work/map/Map.rbxmx` (writes `work/map/spec.json`) |
| arena / greybox | `python $S/plan.py $G/design/map.json --prove -o $G/work/map/plan.png` (look at it), then `python $S/emit.py $G/design/map.json --rbxmx $G/work/map/Map.rbxmx` |

Upload only when the brief names the owner. A group game uploads with
`ROBLOX_API_KEY` = the group key, `ROBLOX_GROUP_ID` set and `ROBLOX_USER_ID`
unset, or the map ships user-owned ids. A game that clones template meshes from
code needs `kit_templates.py --probe ... --textures ... --out ...`, whose probe
JSON comes from one Studio call: hand that call to the parent and bake after.

## 4. The gates (every route ends here)

```bash
# the prover for the route, always into work/map/report.json:
python $S/prove.py $G/design/map.json --json $G/work/map/report.json              # terrain, arena (a prover-format spec)
python $S/prove_line.py --spec work/map/spec.json --json $G/work/map/report.json  # line: every gate open, then each closed
python $S/prove_road.py --spec work/map/spec.json --json $G/work/map/report.json  # route: C1-C17
# a map whose map.json has game_names (every blockout-based map):
python $S/check_contract.py --reference $G/work/map/blockout_reference.rbxmx \
    --candidate $G/work/map/Map.rbxmx --map $G/design/map.json \
    --manifest $G/work/map/blockout_manifest.json --json $G/work/map/contract.json
python $S/lighting.py stylised_day -o $G/work/map/lighting.lua   # golden_hour is for thumbnails
```

Done when `report.json` says PASS. **UNVERIFIABLE
is not a pass.** If the prover fails, say which check and why rather than
re-running until it passes; an asymmetric result on symmetric geometry is a bug.

Traps that exit cleanly on a broken map: nothing may sit at exactly y=0 (Studio
paints its grid there), so read the EMITTED heights, not the spec's; `volume.lift`
defaults differ by route and must be a multiple of 4 on terrain. A boundary is TWO
things, a scenery ring and an invisible wall, because mesh collision has a door at
every seam. Dressing must not move, rename, re-parent or resize a part the game
finds by name.

Report back: every artifact path (blockout reference + manifest, Map.rbxmx or
dressing.json + assets.json, plan.png, lighting.lua), `report.json` with the
verdict of each check by name, the contract result, part and mesh counts, reused
models versus newly generated assets, every reference image you looked at, and
the Studio steps the parent must run (including "set every `BlockoutLabel.Enabled
= false`, count 0 left"). **Report the defects you hit, not only the output.**
