# roblox-cutscene local settings (copy to LOCAL.md and fill in)

`LOCAL.md` is yours and is never shared.

- Python: the interpreter that has `Pillow`, `numpy` and `scipy` installed (`python -c "import PIL, numpy, scipy"`; scipy is only for `cut_sheet.py`). Value:
- Projects folder: where `new_project.py` creates your cutscene projects (any folder you own). Value:
- Studio MCP server: which MCP server runs `execute_luau` and `screen_capture` for you (the Roblox Studio MCP), used for install, previews and playtests. Value:
- Studio window title (for `record.py --title`): the exact title of your Studio window while the place is open, e.g. `<Place name> - Roblox Studio`. Value:
- Local server port: the port you serve each project on for `install.lua` / `install_kits.lua` (one per project; default in the scripts is 8790). Value:
- ffmpeg: on PATH for `record.py` and `sheet.py` (check with `ffmpeg -version`). Value:
- Browser for storyboards: Microsoft Edge or Google Chrome, found automatically by `storyboard/render.py`; note its path if it is not in the usual place or on PATH. Value:
- Blender (only for `fracture/fracture.py`): set the `BLENDER` environment variable to blender(.exe) if it is not on PATH or under Program Files. Value:
- Building meshes folder (only for destruction): the folder of your own building GLBs that `fracture.py --kit` reads. Value:
- Lune (only for `make_bundle.py`): on PATH, or set `LUNE_CWD` to a folder whose aftman/rokit toml lists it. Value:
- Sound bank (optional): where your shared roblox-sfx bank lives; default `<this skill>/assets/sfx/bank.json`, or pass `load_bank(path=...)`. Value:
- Kits folder (optional): where earlier projects' roblox-vfx Studio kits live, for `kits.py add --from`. Value:
- ROBLOX_API_KEY and ROBLOX_USER_ID (env var names only, never the values): Open Cloud key and your user id, used by `upload_images.py`, `fracture.py` (through the roblox-3d-model skill's `upload_asset.py`) and `make_bundle.py --upload`. Set them in your shell, not here.
