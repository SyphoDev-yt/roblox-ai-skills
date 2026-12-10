# roblox-vfx local settings (copy to LOCAL.md and fill in)

- ROBLOX_VFX_LIB (a folder path; also settable as an environment variable of the same name): your VFX library folder. It holds `harvested/`, `recipes/`, `compositions/`, `index.json` and `.cache/`. Pick a folder OUTSIDE this skill folder, ideally not inside a cloud-synced folder. Every script reads it when `--lib` is not given. Value:
- Studio bridge: which MCP server runs `execute_luau` and `screen_capture` for you (Roblox's official Studio MCP, recommended; or the older third-party `robloxstudio-mcp`). Value:
- Sink port: the localhost port `recipe_server.py` listens on (default 48752; change it only if it clashes). Value:
- Studio window: you need Studio maximised and in the foreground for desktop screenshots (see trap 5). Nothing to fill in.
- Blender: full path to `blender.exe` (or just `blender` if it is on PATH). The mesh generators in `sim/mesh/` and `scripts/offline/obj2fbx.py` run it headless. On Windows it is usually under `C:/Program Files/Blender Foundation/Blender <version>/`. Value:
- Lune folder: a folder whose `aftman.toml` or `rokit.toml` lists Lune, so `lune run sim/tools/lune/*.luau` works from there (the pre-Studio compile and build checks). `scripts/offline/harvest_files.py` also needs `aftman` on PATH (it pins Lune 0.8.9 in its own work folder). Value:
- VFX research folder: where your reference stills, frame strips and render output go (heavy files, never inside the skill). Pick a folder OUTSIDE this skill folder. Value:
- Open Cloud key: only the NAME of the environment variable that holds your Roblox Open Cloud API key, if you upload meshes and textures with a script. Never write the key itself here. Value:
- Optional Python extras, only for the tools that need them: Playwright + Chromium (`sim/tools/headless_strip.py`), `zstandard` (offline file harvest), `opencv-python` (`scripts/offline/take_frames.py`). Write which are installed. Value:
- Texture library and meshes: built once by the "First run" commands in SKILL.md. Write "built" here when done. Value:
