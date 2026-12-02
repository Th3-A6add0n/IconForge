#!/usr/bin/env python
"""Build a standalone, single-file portable package of IconForge.

Detects the host OS automatically:
    - Windows  -> dist/IconForge.exe    (with an .ico app icon)
    - macOS    -> dist/IconForge        (with an .icns app icon)
    - Linux    -> dist/IconForge        (no icon)

Usage:
    python build.py            # build the executable for this platform
    python build.py --zip      # additionally create a zip archive (opt-in)
"""

import argparse
import io
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP_NAME = "IconForge"
ASSETS = ROOT / "assets"
ICON_SVG = ASSETS / "app_icon.svg"

PLATFORM_KIND = {"win32": "win", "darwin": "mac", "linux": "linux"}


def platform_kind():
    kind = PLATFORM_KIND.get(sys.platform)
    if kind is None:
        # best effort: everything else defaults to Linux-style binary
        return "linux"
    return kind


def target_name():
    return f"{APP_NAME}.exe" if sys.platform == "win32" else APP_NAME


def render_app_icon():
    """Regenerate the app icon (.ico/.icns/.png) from the .svg source."""
    import resvg_py
    from PIL import Image

    target = 512
    png_bytes = resvg_py.svg_to_bytes(svg_path=str(ICON_SVG), width=target, height=target)
    img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    img.save(ASSETS / "app_icon.png", format="PNG", optimize=True)

    kind = platform_kind()
    if kind == "win":
        img.save(ASSETS / "app_icon.ico", format="ICO",
                 sizes=[(s, s) for s in [16, 32, 48, 64, 128, 256, 512]],
                 bitmap_format="png", optimize=True)
        print("  [icon] regenerated app_icon.ico")
    if kind == "mac":
        # .icns is only needed on macOS; reuse the package's own encoder.
        from iconforge.converter import convert_any
        convert_any(str(ICON_SVG), str(ASSETS / "app_icon.icns"),
                    [16, 32, 64, 128, 256, 512], ".icns")
        print("  [icon] regenerated app_icon.icns")


def run(cmd, desc):
    print(f"  > {desc}")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(f"Build failed: {desc}")


def build(zip_package=False):
    kind = platform_kind()
    print("=" * 60)
    print(f"  {APP_NAME} - single-file portable build ({kind})")
    print("=" * 60)

    print("\n[1/4] Preparing assets")
    render_app_icon()

    print("\n[2/4] Cleaning previous build")
    for d in (ROOT / "build", ROOT / "dist"):
        if d.exists():
            shutil.rmtree(d)

    print("\n[3/4] Packaging with PyInstaller (onefile)")
    name = target_name()
    add_data = f"{ASSETS}{';' if sys.platform == 'win32' else ':'}assets"

    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--onefile",
        "--name", APP_NAME,
        "--add-data", add_data,
        "--collect-all", "resvg_py",
        "--hidden-import", "iconforge",
    ]
    # App icon per platform (macOS wants .icns, Windows wants .ico)
    if kind == "win":
        args += ["--icon", str(ASSETS / "app_icon.ico")]
    elif kind == "mac":
        icns = ASSETS / "app_icon.icns"
        if icns.exists():
            args += ["--icon", str(icns)]
    args += ["main.py"]

    run(args, f"pyinstaller ({kind})")

    exe = ROOT / "dist" / name
    if sys.platform == "win32" and not exe.exists():
        print("      ERROR: executable not found after build")
        raise SystemExit(1)
    if sys.platform != "win32" and not exe.exists():
        print("      ERROR: executable not found after build")
        raise SystemExit(1)

    print("\n[4/4] Done")
    print(f"      built: {exe}")

    if zip_package:
        zip_path = ROOT / "dist" / f"{APP_NAME}-{kind}-portable.zip"
        if zip_path.exists():
            zip_path.unlink()
        print(f"      zipping: {zip_path.name}")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(exe, f"{APP_NAME}/{name}")
        print(f"      archive ready: {zip_path}")

    print("\n" + "=" * 60)
    print(f"  {APP_NAME} - portable build finished ({kind})")
    print(f"  {exe}")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build a portable IconForge executable")
    parser.add_argument("--zip", action="store_true",
                        help="also create a zip archive (off by default)")
    args = parser.parse_args()
    build(zip_package=args.zip)
