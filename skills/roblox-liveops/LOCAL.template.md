# LOCAL.md for roblox-liveops

Copy this file to `LOCAL.md` and fill it in. `LOCAL.md` is yours and is never shared.
Never write a key here; record only the NAME of the environment variable that holds it.

Each game's own settings (place ids, store names, funnels, shop) live in its `design/liveops.json`, made by
`liveops.py init`. This file holds only what is about your machine.

## Tools

- lune on PATH (the gates read your Luau config through it; `selftest.py` needs it too). If a toolchain manager
  such as Aftman or Rokit pins it per project, note which:
- Python 3 (standard library only).
- create-roblox-game installed beside this skill (for `push_sources.py` / `rbxmx_apply.py` when Rojo is down),
  and roblox-ui for the tutorial card and feedback screen. Note if either is somewhere other than `~/.claude/skills`:

## Keys (environment variable names only)

- Open Cloud key with data-store read on your experience, for `feedback_report.py --pull`: `ROBLOX_API_KEY`

## My games

- Games folder (each game's `design/liveops.json` lives under it):
- For each game: live place id, universe id, test place id (0 until you create one in Creator Hub):
