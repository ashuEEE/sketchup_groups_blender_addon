#!/usr/bin/env python3
"""Package the sketchup_groups/ folder into a Blender-installable add-on zip.

Blender's "Install from Disk..." expects the zip root to contain the add-on
package directory (with __init__.py), not a wrapper folder.
"""

from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "sketchup_groups"
OUTPUT = ROOT / "sketchup_groups_blender_addon.zip"


def main() -> None:
    if not (PACKAGE / "__init__.py").is_file():
        raise SystemExit(f"Cannot find add-on package at {PACKAGE}")

    files = sorted(p for p in PACKAGE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    with zipfile.ZipFile(OUTPUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            zf.write(path, path.relative_to(ROOT).as_posix())

    print(f"Built {OUTPUT} ({OUTPUT.stat().st_size} bytes, {len(files)} files)")


if __name__ == "__main__":
    main()
