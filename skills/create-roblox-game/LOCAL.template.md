# LOCAL.md for create-roblox-game

Copy this file to `LOCAL.md` and fill it in. `LOCAL.md` is yours and is never shared.
Never write a key or token here; record only the NAME of the environment variable that holds it.

## Folders

- Games folder (where every game you make lives; section mode records its games
  here in `.section-games.json`). `section.py` reads the `ROBLOX_GAMES_HOME`
  environment variable and defaults to `~/Projects/Roblox-Games`:
- Skills folder. The scripts and the commands in SKILL.md assume
  `~/.claude/skills`; if you installed elsewhere, note it here and adjust the paths:

## Tools (preflight.py checks these live)

- Blender, only needed for the mesh, animation and render stages. `preflight.py`
  finds it on PATH or under `C:/Program Files/Blender Foundation`; if it is
  elsewhere, put it on PATH and note the path here:
- Rojo (7.6.1 or later), Wally, Selene, StyLua and Lune must be on PATH (a
  toolchain manager such as Rokit or Aftman installs them). Note how you installed them:

## Roblox Studio MCP

- Which server is connected (use the built-in Studio MCP, and only one server
  at a time; see `references/mcp.md`):

## Accounts and keys (names only, never values)

- Open Cloud key, for upload, publish and save checks (environment variable name,
  normally `ROBLOX_API_KEY`). A group-owned game needs a key created for that group:
- Default place id for `place_state.py` (environment variable `ROBLOX_PLACE_ID`,
  optional; each game also records its own ids in `design/game.json` under `publish`):
- Kaggle: not used. Its terms ban this use; see roblox-3d-model.

## My preferences

(optional: build end to end or one section per session by default, art style,
genres you like, things you never want)
