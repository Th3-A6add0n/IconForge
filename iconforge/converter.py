"""Core image loading and ICO/ICNS encoding."""

import io
import os
import struct
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps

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
            img = ImageOps.exif_transpose(img)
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


def _normalize_format(output_format):
    fmt = str(output_format or ".ico").strip().lower()
    if not fmt.startswith("."):
        fmt = "." + fmt
    if fmt not in config.SUPPORTED_OUTPUTS:
        raise UnsupportedFormatError(f"Unsupported output format: {output_format}")
    return fmt


def _normalize_sizes(sizes, output_format=".ico"):
    raw_sizes = config.DEFAULT_SIZES if sizes is None else sizes
    normalized = set()
    try:
        for raw in raw_sizes:
            size = int(raw)
            if size > 0:
                normalized.add(size)
    except (TypeError, ValueError) as e:
        raise ConversionError(f"Invalid icon size: {e}") from e

    normalized = sorted(normalized)
    if not normalized:
        raise ConversionError("No valid sizes selected")
    if output_format == ".ico":
        too_large = [s for s in normalized if s > config.ICO_MAX_SIZE]
        if too_large:
            raise ConversionError(
                f"ICO supports sizes up to {config.ICO_MAX_SIZE} px "
                f"(got {too_large[-1]} px). Use ICNS for larger sizes."
            )
    return normalized


def _square_frame(image, size):
    """Scale to fit a square frame without distortion, padding transparent."""
    size = max(1, int(size))
    return ImageOps.pad(
        image,
        (size, size),
        method=Image.LANCZOS,
        color=(0, 0, 0, 0),
        centering=(0.5, 0.5),
    )


def _write_ico(image, sizes, out_path):
    """Encode ICO from a single source image (resize done by Pillow)."""
    # ICO directory entries can only express 1-256 px and Pillow skips sizes
    # larger than the supplied image, so build one square base at max size.
    base = _square_frame(image, max(sizes))
    base.save(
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
        img = frames[size]
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        png_data = buf.getvalue()
        type_code = _ICNS_TYPES[size].encode("ascii")
        body_parts.append(type_code + struct.pack(">I", len(png_data) + 8) + png_data)

    body = b"".join(body_parts)
    total = 8 + len(body)
    with open(out_path, "wb") as fh:
        fh.write(b"icns" + struct.pack(">I", total) + body)


def save_icon(image, sizes, out_path, output_format=".ico"):
    output_format = _normalize_format(output_format)
    sizes = _normalize_sizes(sizes, output_format)

    if output_format == ".icns":
        frames = {}
        for size in sizes:
            target = _snap_size(size)
            frames[target] = _square_frame(image, target)
        _write_icns(frames, out_path)
    else:
        _write_ico(image, sizes, out_path)
    return str(out_path)


def convert_any(input_path, output_path=None, sizes=None,
                output_format=".ico", target_size=None):
    """Load -> resize -> encode. Returns (output_path, resolved_sizes)."""
    output_format = _normalize_format(output_format)
    sizes = _normalize_sizes(sizes, output_format)

    input_path = Path(input_path)
    if output_path is None:
        output_path = input_path.with_suffix(output_format)
    output_path = Path(output_path)

    image = load_image(input_path, target_size=max(sizes))
    resolved = sorted({_snap_size(s) if output_format == ".icns" else s for s in sizes})
    save_icon(image, sizes, output_path, output_format)

    return str(output_path), resolved


@dataclass
class BatchResult:
    """Outcome of converting one image in a batch."""

    input_path: str
    output_path: str
    sizes: list = field(default_factory=list)
    error: str = ""

    @property
    def ok(self):
        return not self.error


def _path_key(path):
    """Normalized path key so collisions are detected case-insensitively."""
    try:
        return os.path.normcase(os.path.abspath(os.fspath(path)))
    except (OSError, ValueError):
        return os.path.normcase(str(path))


def plan_output_paths(input_paths, output_format=".ico"):
    """Pick an output path beside each source without clobbering inputs.

    Existing files are overwritten as before, but outputs never overwrite a
    file that is also part of the same batch, and two inputs that would map to
    the same output (e.g. icon.png + icon.jpg) get a " (2)" suffix.
    """
    output_format = _normalize_format(output_format)
    input_paths = [Path(p) for p in input_paths]

    reserved = {_path_key(path) for path in input_paths}
    used = set()
    plans = []

    for input_path in input_paths:
        base = input_path.with_suffix(output_format)
        candidate = base
        counter = 2
        while _path_key(candidate) in reserved or _path_key(candidate) in used:
            candidate = base.with_name(f"{base.stem} ({counter}){base.suffix}")
            counter += 1
        used.add(_path_key(candidate))
        plans.append((input_path, candidate))

    return plans


def convert_batch(input_paths, sizes=None, output_format=".ico", progress=None):
    """Convert multiple images, capturing per-file failures.

    ``progress`` is called as ``progress(index, total, input_path)`` before
    each file is converted (index is 1-based). Returns a list of BatchResult.
    """
    output_format = _normalize_format(output_format)
    sizes = _normalize_sizes(sizes, output_format)
    plans = plan_output_paths(input_paths, output_format)

    results = []
    total = len(plans)
    for index, (input_path, output_path) in enumerate(plans, 1):
        if progress is not None:
            progress(index, total, str(input_path))
        try:
            out_path, resolved = convert_any(
                input_path, output_path, sizes, output_format
            )
            results.append(BatchResult(str(input_path), out_path, list(resolved)))
        except Exception as e:
            results.append(BatchResult(str(input_path), str(output_path), [], str(e)))
    return results
