"""Application configuration constants."""

APP_NAME = "IconForge"
APP_VERSION = "1.1.0"
APP_DESCRIPTION = "Image to ICO/ICNS Converter"

# ICO directory entries cannot express sizes above 256 px.
ICO_MAX_SIZE = 256

# Standard icon sizes (px) offered in the UI, small -> large
ICO_SIZES = [16, 20, 24, 32, 48, 64, 72, 96, 128, 144, 152, 256]
# ICNS can embed sizes larger than ICO's 256 px directory limit.
ICNS_SIZES = [16, 32, 48, 64, 128, 256, 512]
UI_SIZES = sorted(set(ICO_SIZES) | set(ICNS_SIZES))

# Presets: name -> list of sizes
SIZE_PRESETS = {
    "Small": [16, 24, 32],
    "Standard": [16, 32, 48, 64],
    "Large": [64, 128, 256],
    "Complete": [16, 32, 48, 64, 128, 256],
    "Windows": [16, 32, 48, 256],
    "Web": [16, 32, 64, 128],
}

DEFAULT_SIZES = [16, 32, 48, 64, 128, 256]

# Supported input formats: extension -> human readable label
SUPPORTED_EXTENSIONS = {
    ".png": "PNG image",
    ".jpg": "JPEG image",
    ".jpeg": "JPEG image",
    ".bmp": "BMP image",
    ".gif": "GIF image",
    ".webp": "WebP image",
    ".tif": "TIFF image",
    ".tiff": "TIFF image",
    ".ico": "ICO image",
    ".svg": "SVG vector image",
    ".svgz": "SVG vector image (compressed)",
}

SUPPORTED_OUTPUTS = {
    ".ico": "Windows Icon (.ico)",
    ".icns": "macOS Icon (.icns)",
}

# Max image dimension when loading non-SVG images (px). Larger images are
# downscaled before resizing to keep memory usage bounded.
MAX_SOURCE_DIMENSION = 4096

# Render scale applied to SVG input (resvg). Higher = sharper raster.
SVG_RENDER_SCALE = 4

# Minimum source dimension to track (SVG is rasterized at max(target*scale, ...))
SVG_DEFAULT_SIZE = 512

PROGRESS_START = 10
PROGRESS_RENDER = 40
PROGRESS_RESIZE = 70
PROGRESS_COMPLETE = 100
