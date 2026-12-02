"""Core image loading and ICO/ICNS encoding."""

import io
import struct
from pathlib import Path

from PIL import Image

from . import config


class ConversionError(Exception):
    """Raised for user-facing conversion failures."""


class UnsupportedFormatError(ConversionError):
    pass


class InvalidImageError(ConversionError):
    pass


class ImageLoadError(ConversionError):
    pass


def is_supported_input(file_path):
    try:
        ext = Path(file_path).suffix.lower()
    except (OSError, ValueError):
        return False
    return ext in config.SUPPORTED_EXTENSIONS


def _load_svg(file_path, target_size=None):
    """Rasterize an SVG file via resvg-py into a Pillow image."""
    try:
        import resvg_py
    except ImportError as e:
        raise ImageLoadError(
            "SVG support requires the 'resvg-py' package. "
            "Install it with: pip install resvg-py"
        ) from e

    render_size = None
    if target_size:
        render_size = max(target_size, config.SVG_DEFAULT_SIZE) * config.SVG_RENDER_SCALE
    else:
        render_size = config.SVG_DEFAULT_SIZE * config.SVG_RENDER_SCALE

    png_bytes = resvg_py.svg_to_bytes(
        svg_path=str(file_path),
        width=render_size,
        height=render_size,
    )
    img = Image.open(io.BytesIO(png_bytes))
    return img.convert("RGBA")


def load_image(file_path, target_size=None):
    """Load any supported input into an RGBA Pillow image."""
    file_path = Path(file_path)
    if not file_path.exists():
        raise ConversionError(f"File not found: {file_path}")
    if not file_path.is_file():
        raise ConversionError(f"Not a file: {file_path}")

    ext = file_path.suffix.lower()
    if ext not in config.SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(f"Unsupported format: {ext}")

    try:
        if ext in (".svg", ".svgz"):
            try:
                return _load_svg(file_path, target_size)
            except (ConversionError, ImageLoadError):
                raise
            except Exception as e:
                raise ImageLoadError(f"SVG rasterization failed: {e}") from e

        with Image.open(file_path) as img:
            img.load()
            if img.mode != "RGBA":
                img = img.convert("RGBA")
            img = img.copy()

        w, h = img.size
        max_dim = max(w, h)
        if max_dim > config.MAX_SOURCE_DIMENSION:
            scale = config.MAX_SOURCE_DIMENSION / max_dim
            img = img.resize(
                (max(1, int(w * scale)), max(1, int(h * scale))),
                Image.LANCZOS,
            )
        return img
    except ConversionError:
        raise
    except Exception as e:
        raise InvalidImageError(f"Could not read image '{file_path}': {e}") from e


def _render_sizes(image, sizes, target_size=None):
    """Render the source image at each requested size."""
    if target_size is not None:
        # SVG was already rasterized at high detail; resize straight away.
        # If the image is smaller than the target, scale it up slightly.
        pass
    frames = {}
    for size in sizes:
        size = max(1, int(size))
        frames[size] = image.resize((size, size), Image.LANCZOS)
    return frames


def _write_ico(image, sizes, out_path):
    """Encode ICO from a single source image (resize done by Pillow)."""
    image.save(
        out_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        bitmap_format="png",
        optimize=True,
    )


# Standard PNG-based .icns chunk type codes (PNG payloads, macOS 10.7+).
_ICNS_TYPES = {
    16: "icp4",
    32: "icp5",
    48: "icp6",
    64: "ic12",
    128: "ic07",
    256: "ic08",
    512: "ic09",
    1024: "ic10",
}


def _snap_size(size):
    """Best-matching known icns size for an arbitrary requested size."""
    return min(_ICNS_TYPES, key=lambda s: abs(s - size))


def _write_icns(frames, out_path):
    """Encode {size: PIL.Image} as a macOS .icns file."""
    body_parts = []
    for size in sorted(frames):
        snapped = _snap_size(size)
        img = frames[size]
        if img.size[0] != snapped:
            img = img.resize((snapped, snapped), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        png_data = buf.getvalue()
        type_code = _ICNS_TYPES[snapped].encode("ascii")
        body_parts.append(type_code + struct.pack(">I", len(png_data) + 8) + png_data)

    body = b"".join(body_parts)
    total = 8 + len(body)
    with open(out_path, "wb") as fh:
        fh.write(b"icns" + struct.pack(">I", total) + body)


def save_icon(image, sizes, out_path, output_format=".ico"):
    output_format = output_format.lower()
    sizes = sorted({int(s) for s in sizes if int(s) > 0})

    if output_format == ".icns":
        frames = {}
        for size in sizes:
            target = _snap_size(size)
            frames[target] = image.resize((target, target), Image.LANCZOS)
        _write_icns(frames, out_path)
    else:
        _write_ico(image, sizes, out_path)
    return str(out_path)


def convert_any(input_path, output_path=None, sizes=None,
                output_format=".ico", target_size=None):
    """Load -> resize -> encode. Returns (output_path, resolved_sizes)."""
    output_format = output_format.lower()
    if output_format not in (".ico", ".icns"):
        output_format = ".ico"

    sizes = sorted({int(s) for s in (sizes or config.DEFAULT_SIZES) if int(s) > 0})
    if not sizes:
        raise ConversionError("No valid sizes selected")

    input_path = Path(input_path)
    if output_path is None:
        output_path = input_path.with_suffix("." + output_format.lstrip("."))
    output_path = Path(output_path)

    image = load_image(input_path, target_size=max(sizes))
    resolved = sorted({_snap_size(s) if output_format == ".icns" else s for s in sizes})
    save_icon(image, sizes, output_path, output_format)

    return str(output_path), resolved
