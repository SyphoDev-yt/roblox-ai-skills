"""Emit the settings page spec (accessibility + audio) for the build route.

    python settings_page.py --out specs/settings.json [--theme theme.json] [--title SETTINGS]
                            [--accent blue] [--name SettingsPage]

Then build and gate it like any page:

    python ui_build.py specs/settings.json --out mockups --icons icons --png --model --luau
    python verify_ui.py specs/settings.json --icons icons      # the spec gates itself pseudo-localised

The page is two columns of three rows from ui_kit.settings_page(): camera shake,
reduce flashing, text size | music, sound effects, menu sounds. Every control
carries a `setting` key; references/SettingsController.client.lua turns presses
into Player ATTRIBUTES of the same name, which is what other code reads:

    SettingShake          number 0..1   camera shake multiplier (0 = off)
    SettingReducedFlash   bool          true = no full-screen flashes, partial flicker
    SettingTextScale      number 1..1.3 multiplier on every UITextSizeConstraint
    SettingMusic / SettingSFX / SettingUI   number 0..1, passed to Sfx.setVolume

The icons it needs are `plus` and `minus` (scripts/glyphs.py draws both).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui_kit  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--theme", default="theme.json",
                    help="theme path as the SPEC will reference it (relative to the spec)")
    ap.add_argument("--title", default="SETTINGS")
    ap.add_argument("--accent", default="blue")
    ap.add_argument("--name", default="SettingsPage")
    a = ap.parse_args()
    spec = ui_kit.settings_page(a.name, a.title, a.accent, a.theme)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"[spec] {out}  {spec['name']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
