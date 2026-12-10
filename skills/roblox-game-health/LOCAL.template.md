# LOCAL.md for roblox-game-health

Copy this file to `LOCAL.md` and fill it in. `LOCAL.md` is yours and is never shared.
Never write a key here; record only the NAME of the environment variable that holds it.

## My game(s)

- Game project folder (holds `design/liveops.json` and/or `design/health.json`; reports go in `work/stats/`):
- Universe id (Creator Hub > the experience; or set the `ROBLOX_UNIVERSE_ID` environment variable):
- Place id of the live place (also `place.live_place_id` in `design/liveops.json`):
- Badge ids worth counting, as `Name=badgeId` (optional; a launch badge is a unique-player proxy):
- My own and test account user ids, to put in health.json `exclude_users`:

## Save layout (for saves.py)

- DataStore names: player store, feedback store, health-log store. Default: the `stores` in roblox-liveops'
  `design/liveops.json`; otherwise `player_store`, `feedback_store`, `log_store` in `design/health.json`:
- Where the funnel ledger sits in a save (default `liveops`, i.e. `save.liveops.steps`, roblox-liveops' schema):
- Economy and progress field paths (see `templates/health.example.json`):

## Keys (environment variable names only)

- Analytics key, personal user key with `universe.analytics:read` (+ optional ad and data-store read scopes):
  `ROBLOX_ANALYTICS_KEY`
- Group key for a group-owned game's data stores (optional): `ROBLOX_GROUP_KEY`

## Tools

- Studio MCP for reading saves through Studio (only when the key has no data-store scopes). saves.py uses
  create-roblox-game's `studio_mcp.py`; if create-roblox-game is installed elsewhere than
  `~/.claude/skills`, set `CREATE_ROBLOX_GAME_SCRIPTS` to its `scripts` folder:
