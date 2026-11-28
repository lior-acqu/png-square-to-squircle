#!/usr/bin/env python3
"""
Crop a square PNG to a squircle (superellipse) shape.

The squircle is the set of points satisfying

    |x|^n + |y|^n <= 1

in coordinates normalised so the image spans [-1, 1] on both axes.
Everything outside becomes fully transparent. Pixels that straddle the
boundary get their alpha scaled by the fraction of the pixel's area that
lies inside the curve (estimated by supersampling the pixel), so edges
come out smoothly anti-aliased.

Usage:
    python squircle.py input.png a              # Apple-style (n = 5)
    python squircle.py input.png 4              # classic squircle
    python squircle.py input.png 6 -o out.png
    python squircle.py input.png                # asks for the shape
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

# Apple's app-icon outline is commonly approximated by a superellipse
# with exponent 5. (Apple's real mask is a continuous-curvature rounded
# rectangle; n = 5 is the standard superellipse approximation of it.)
APPLE_EXPONENT = 5.0

DEFAULT_SUPERSAMPLE = 16  # 16x16 = 256 samples per edge pixel -> full 8-bit alpha precision


def parse_shape(value: str) -> float:
    """Turn the user's shape choice into an exponent: 'a' or an even integer >= 2."""
    value = value.strip().lower()
    if value == "a":
        return APPLE_EXPONENT
    try:
        n = int(value)
    except ValueError:
        raise ValueError(f"'{value}' is not 'a' or an integer") from None
    if n < 2 or n % 2 != 0:
        raise ValueError(f"exponent must be an even number >= 2, got {n}")
    return float(n)


def squircle_coverage(size: int, n: float, supersample: int = DEFAULT_SUPERSAMPLE) -> np.ndarray:
    """
    Return a (size, size) float array in [0, 1]: the fraction of each pixel
    that lies inside |x|^n + |y|^n <= 1.

    Pixel i covers [i, i+1] in pixel space, mapped linearly onto [-1, 1].
    Interior/exterior pixels are classified cheaply; only pixels near the
    curve are supersampled.
    """
    scale = 2.0 / size  # width of one pixel in normalised units
    centers = (np.arange(size) + 0.5) * scale - 1.0
    ax = np.abs(centers)

    # r(x, y) = (|x|^n + |y|^n)^(1/n) is the L^n norm. Any norm with n >= 2
    # satisfies |r(p) - r(q)| <= ||p - q||_n <= ||p - q||_2, so r changes by
    # at most the half-diagonal across a pixel. Pixels whose centre is
    # farther than that from r = 1 are entirely inside or entirely outside.
    r = (ax[None, :] ** n + ax[:, None] ** n) ** (1.0 / n)
    half_diag = scale * np.sqrt(2.0) / 2.0

    coverage = (r <= 1.0).astype(np.float64)
    edge_rows, edge_cols = np.nonzero(np.abs(r - 1.0) <= half_diag)

    if edge_rows.size:
        # Sub-sample offsets within a pixel (in normalised units), centred in each sub-cell.
        offs = ((np.arange(supersample) + 0.5) / supersample - 0.5) * scale
        # Shapes: (E, S) for x and y sample coordinates of each edge pixel.
        xs = np.abs(centers[edge_cols][:, None] + offs[None, :]) ** n
        ys = np.abs(centers[edge_rows][:, None] + offs[None, :]) ** n
        # (E, S, S) grid of |x|^n + |y|^n for every sub-sample.
        inside = (ys[:, :, None] + xs[:, None, :]) <= 1.0
        coverage[edge_rows, edge_cols] = inside.mean(axis=(1, 2))

    return coverage


def crop_to_squircle(img: Image.Image, n: float, supersample: int = DEFAULT_SUPERSAMPLE) -> Image.Image:
    width, height = img.size
    if width != height:
        raise ValueError(f"image must be square, got {width}x{height}")

    rgba = np.array(img.convert("RGBA"), dtype=np.float64)
    coverage = squircle_coverage(width, n, supersample)
    # Multiply existing alpha so already-transparent areas stay transparent.
    rgba[..., 3] *= coverage
    out = np.clip(np.rint(rgba), 0, 255).astype(np.uint8)
    # Clear colour data on fully transparent pixels for a clean file.
    out[out[..., 3] == 0] = 0
    return Image.fromarray(out, mode="RGBA")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crop a square PNG to a squircle shape.")
    parser.add_argument("input", type=Path, help="square input image (PNG)")
    parser.add_argument(
        "shape",
        nargs="?",
        help="'a' for the Apple icon standard (n=5), or an even exponent such as 4, 6, 8",
    )
    parser.add_argument("-o", "--output", type=Path, help="output PNG (default: <input>_squircle_<n>.png)")
    parser.add_argument(
        "--supersample",
        type=int,
        default=DEFAULT_SUPERSAMPLE,
        help=f"sub-samples per axis for edge pixels (default {DEFAULT_SUPERSAMPLE})",
    )
    args = parser.parse_args(argv)

    shape = args.shape
    if shape is None:
        shape = input("Shape: 'a' for Apple standard, or an even exponent (e.g. 4): ")
    try:
        n = parse_shape(shape)
    except ValueError as e:
        parser.error(str(e))
    if args.supersample < 1:
        parser.error("--supersample must be >= 1")

    try:
        img = Image.open(args.input)
        img.load()
    except (OSError, FileNotFoundError) as e:
        print(f"error: cannot open {args.input}: {e}", file=sys.stderr)
        return 1

    try:
        result = crop_to_squircle(img, n, args.supersample)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    label = "apple" if shape.strip().lower() == "a" else str(int(n))
    output = args.output or args.input.with_name(f"{args.input.stem}_squircle_{label}.png")
    result.save(output, format="PNG")
    print(f"Saved {output} (n = {n:g}, {img.width}x{img.height})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
