# ⚠️ CuckCoded Project ⚠️

# <img src="https://raw.githubusercontent.com/Th3-A6add0n/IconForge/8336ca705b59684765123c8b797343d06516d8184b69767b174dd3073f921a70/assets/app_icon.svg" alt="Alt Text" height="60"> IconForge — Image to ICO / ICNS Converter

A small, portable desktop app that turns one or many images into multi-resolution
**Windows ICO** or **macOS ICNS** icons — with full SVG vector support.

## Features

- **Batch conversion** — select or drop multiple images (or a whole folder) and
  convert them all in one run, with per-file progress and a failure summary
- **Drag & drop** any supported image onto the window (or click Browse)
- **Input formats:** PNG, JPEG/JPG, BMP, GIF, WebP, TIFF, ICO, **SVG / SVGZ**
  (SVG is rasterized at high resolution via [resvg-py](https://pypi.org/project/resvg-py/)
  so icons stay crisp at every size and on Retina/hi-DPI screens)
- **Output formats:**
  - `.ico` — Windows icon (16 px – 256 px, PNG-compressed entries)
  - `.icns` — macOS icon (`ic07`/`ic08`/`ic09`/`ic10`/`icp4`/`icp5`/`icp6`/`ic12`, PNG payloads)
- **Size presets** (Small / Standard / Large / Complete / Windows / Web) plus
  per-size checkboxes from 16 px up to 512 px (512 px is ICNS-only)
- **Standalone portable package** — no Python install required on the target machine

## Screenshots / CLI

```bash
# run from source
python main.py

# or as a module
python -m iconforge
```

## Install (development)

```bash
pip install -r requirements.txt
python main.py
```

## Building the portable package

`python build.py` **auto-detects the host OS** and produces the right
single-file executable:

| Host OS            | Output          | App icon              |
|--------------------|-----------------|-----------------------|
| Windows            | `dist/IconForge.exe`  | generated `.ico`  |
| macOS              | `dist/IconForge`       | generated `.icns` |
| Linux              | `dist/IconForge`       | —                  |

```bash
pip install -r requirements-dev.txt
python build.py          # single-file executable for this platform
python build.py --zip    # OPTIONAL: also create a zip next to the binary
```

## How it works

1. Each queued image is loaded (SVG via `resvg-py`, everything else via Pillow)
2. It is resized (Lanczos) to each selected size, preserving aspect ratio with
   transparent padding for non-square sources
3. `.ico` output uses Pillow's ICO writer (PNG-compressed frames)
4. `.icns` output is hand-assembled per [Apple's spec](https://en.wikipedia.org/wiki/Apple_Icon_Image_format):
   an 8-byte header plus one chunk per entry. Sizes are snapped to the standard
   PNG-based chunk types (16→`icp4`, 32→`icp5`, 48→`icp6`, 64→`ic12`,
   128→`ic07`, 256→`ic08`, 512→`ic09`, 1024→`ic10`).
5. In a batch, icons are written next to their source files. If two inputs would
   produce the same output name, the later one gets a ` (2)` suffix, and outputs
   never overwrite another file that is part of the same batch.

## Project layout

```
IconForge/
├── iconforge/
│   ├── __init__.py
│   ├── __main__.py
│   ├── config.py        # sizes, presets, supported extensions
│   ├── converter.py     # loading, resizing, ICO/ICNS encoding
│   └── gui.py           # PySide6 drag & drop GUI
├── assets/
│   ├── app_icon.svg     # app icon source (editable)
│   ├── app_icon.ico     # generated at build time
│   └── app_icon.png
├── main.py              # dev entry point
├── build.py             # portable-package build
├── requirements.txt
├── requirements-dev.txt
├── LICENSE
└── README.md
```

## Notes

- `.icns` is the macOS icon container; Windows cannot open it and vice versa.
- ICO directory entries max out at 256 px, so 512 px is only available for ICNS.
- PNG-compressed `.ico` entries need Windows Vista or later (and macOS preview).
- Large SVGs render at 4× their final size (capped at 2048 px) before being
  downscaled — icons stay sharp without bloating memory.

## License

MIT — see [LICENSE](LICENSE).
