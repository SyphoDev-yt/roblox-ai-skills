"""Upload built .rbxm Animation files as GROUP-owned assets, never twice.

WHY IT EXISTS (2026-11-06): upload_animation.py main() re-uploads every clip in the dump on every run even when
animation_ids.json already holds an id for it, so an interrupted or repeated run creates duplicate assets. Each
game then wrote its own skip-if-recorded wrapper with the clip names and folders hardcoded. This is that wrapper
with paths as arguments.

  python anim_group_upload.py --build <dir with Clip.rbxm> --ids <ids.json> [--group <groupId>]
                              [--key-env ROBLOX_API_KEY] [--suffix _R15] Clip [Clip ...]

The group id is YOUR Roblox group's id (set it in LOCAL.md). --group defaults to the ROBLOX_GROUP_ID env var.
The key needs Assets write on that group.

The key is read from the named env var and never printed. The ids file is rewritten after EACH success, so a
failure part-way leaves every finished upload recorded. A refusal prints the API's status and body verbatim
(from upload_animation.upload) and exits non-zero.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload_animation as UP  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--build", required=True)
ap.add_argument("--ids", required=True)
ap.add_argument("--group", default=os.environ.get("ROBLOX_GROUP_ID"))
ap.add_argument("--key-env", default="ROBLOX_API_KEY")
ap.add_argument("--suffix", default="")
ap.add_argument("--timeout", type=int, default=300)
ap.add_argument("clips", nargs="+")
a = ap.parse_args()
if not a.group:
    raise SystemExit("no group id: pass --group <your group id> or set ROBLOX_GROUP_ID")

key = os.environ.get(a.key_env)
if not key:
    raise SystemExit(f"{a.key_env} is not set")
build = Path(a.build)
missing = [c for c in a.clips if not (build / f"{c}.rbxm").exists()]
if missing:
    raise SystemExit(f"no .rbxm for {missing} in {build}")
ids_p = Path(a.ids)
ids = json.loads(ids_p.read_text(encoding="utf8")) if ids_p.exists() else {}
for name in a.clips:
    if name in ids:
        print(f"{name} already uploaded: {ids[name]} (skipped)")
        continue
    ids[name] = UP.upload(build / f"{name}.rbxm", f"{name}{a.suffix}", {"groupId": str(a.group)}, key, a.timeout)
    ids_p.parent.mkdir(parents=True, exist_ok=True)
    ids_p.write_text(json.dumps(ids, indent=1), encoding="utf8")
    print(f"[upload] {name} -> rbxassetid://{ids[name]}", flush=True)
