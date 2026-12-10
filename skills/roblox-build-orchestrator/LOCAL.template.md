# LOCAL.md for roblox-build-orchestrator

Copy this file to `LOCAL.md` and fill it in. `LOCAL.md` is yours and is never shared.

This skill needs almost nothing machine-specific. Optional settings:

- Run ledger folder (where `run_log.py` keeps each run; default is `./build-runs`
  under the folder you run it from, or pass `--dir`):
- Agents folder, if it is not `~/.claude/agents` (where the worker definitions in
  this skill's `agents/` folder must be copied for Claude Code to find them):
- Studio MCP server name (check with `claude mcp list`). The workers block it with
  `disallowedTools: mcp__Roblox_Studio`; if yours has another name, edit that line in
  each installed worker:
- Model for workers (passed explicitly on every Agent call; the frontmatter is only a default):

Each worker also reads the `LOCAL.md` of the skill it runs (Blender path, rig file,
Kiln folder, API key env var names), so fill those in too.
