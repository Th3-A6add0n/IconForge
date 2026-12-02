# ⚠️ CuckCoded Project ⚠️

# <img src="https://raw.githubusercontent.com/Th3-A6add0n/IconForge/refs/heads/main/assets/app_icon.png" alt="Alt Text" height="50"> IconForge — Image to ICO / ICNS Converter

A small, portable desktop app that turns any image into a multi-resolution
**Windows ICO** or **macOS ICNS** icon — with full SVG vector support.

## Features

- **Drag & drop** any supported image onto the window (or click Browse)
- **Input formats:** PNG, JPEG/JPG, BMP, GIF, WebP, TIFF, ICO, **SVG / SVGZ**
  (SVG is rasterized at high resolution via [resvg-py](https://pypi.org/project/resvg-py/)
  so icons stay crisp at every size and on Retina/hi-DPI screens)
- **Output formats:**
  - `.ico` — Windows icon (16 px – 512 px, PNG-compressed entries)
  - `.icns` — macOS icon (`ic07`/`ic08`/`ic09`/`ic10`/`icp4`/`icp5`/`icp6`/`ic11`/`ic12`, PNG payloads)
- **Size presets** (Small / Standard / Large / Complete / Windows / Web) plus
  per-size checkboxes from 16 px up to 512 px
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

1. The input image is loaded (SVG via `resvg-py`, everything else via Pillow)
2. It is resized (Lanczos) to each selected size
3. `.ico` output uses Pillow's ICO writer (PNG-compressed frames)
4. `.icns` output is hand-assembled per [Apple's spec](https://en.wikipedia.org/wiki/Apple_Icon_Image_format):
   an 8-byte header plus one chunk per entry. Sizes are snapped to the standard
   PNG-based chunk types (16→`icp4`, 32→`icp5`, 48→`icp6`, 64→`ic12`,
   128→`ic07`, 256→`ic08`, 512→`ic09`, 1024→`ic10`).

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
- PNG-compressed `.ico` entries need Windows Vista or later (and macOS preview).
- Large SVGs render at 4× their final size (capped at 2048 px) before being
  downscaled — icons stay sharp without bloating memory.

## License

MIT — see [LICENSE](LICENSE).
