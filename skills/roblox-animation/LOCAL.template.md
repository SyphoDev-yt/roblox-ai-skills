# LOCAL.md for roblox-animation

Copy this file to `LOCAL.md` and fill it in. `LOCAL.md` is yours and is never shared.
Never write a key or token value into any file: set them as environment variables and
record only whether they are set.

## Tools and files

- Path to your R15 rig .blend: (a Blender file with a Rigify-style R15 rig that has FK_* control bones; a free community R15 rig works. Run `calibrate_rig.py` on it first.)
  Value:
- Blender executable: (leave empty if `blender` is on your PATH; otherwise the full path to blender.exe or the Blender binary)
  Value:
- ffmpeg on PATH: (needed for contact sheets and GIFs; check with `ffmpeg -version`)
  Value:
- Rojo on PATH: (only for `upload_animation.py --build`; check with `rojo --version`)
  Value:
- Studio MCP server name: (which MCP server runs `execute_luau` for the Studio builder and real-rig checks; check with `/mcp`)
  Value:

## Uploading clips (only to publish; testing needs no upload)

- ROBLOX_API_KEY (env var NAME): Open Cloud key with Assets write. Set: yes / no
- ROBLOX_USER_ID (env var): your user id, for user-owned uploads. Set: yes / no
- ROBLOX_GROUP_ID (env var) / your group id: the id of YOUR Roblox group, for group-owned games (`anim_group_upload.py --group`, or this env var). Find it in the group's URL on roblox.com.
  Value:
