"""Render the Ustaad app icons (PWA, favicon, Apple touch) with no image library.

    python scripts/make_icons.py            # writes frontend/public/icons/*.png

The mark is the app's talk button: a safety-yellow ring with a steel core and a yellow
microphone. "any" icons are a rounded square; "maskable" icons are full-bleed with the mark
inside the 80% safe zone so Android can crop them to any shape.
"""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "frontend" / "public" / "icons"
STEEL = (24, 32, 39)
YELLOW = (245, 197, 24)
CORE = (30, 40, 49)
SS = 4  # supersampling per axis


def png(path: Path, w: int, h: int, rgba: bytearray) -> None:
    raw = b"".join(b"\x00" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    path.write_bytes(data)


def sample(x: float, y: float, maskable: bool):
    """Colour at normalised point (0..1); None = transparent."""
    k = 0.78 if maskable else 1.0  # shrink the mark into the maskable safe zone
    cx = cy = 0.5
    dx, dy = (x - cx) / k, (y - cy) / k
    # background
    if maskable:
        col = STEEL
    else:
        r = 0.2  # rounded square
        qx, qy = max(abs(x - 0.5) - (0.5 - r), 0), max(abs(y - 0.5) - (0.5 - r), 0)
        if math.hypot(qx, qy) > r:
            return None
        col = STEEL
    d = math.hypot(dx, dy)
    if d <= 0.40:
        col = YELLOW
    if d <= 0.30:
        col = CORE
    # microphone (in yellow) inside the core
    mx, my = dx, dy + 0.03
    # capsule: vertical segment from y=-0.11 to y=0.01, radius 0.055
    seg_y = min(max(my, -0.11), 0.01)
    if math.hypot(mx, my - seg_y) <= 0.055:
        col = YELLOW
    # U-shaped holder: ring radius 0.11, thickness 0.026, lower half
    ring = math.hypot(mx, my + 0.0)
    if my >= -0.01 and abs(ring - 0.11) <= 0.013:
        col = YELLOW
    # stem and foot
    if abs(mx) <= 0.013 and 0.11 <= my <= 0.17:
        col = YELLOW
    if abs(my - 0.17) <= 0.013 and abs(mx) <= 0.06:
        col = YELLOW
    return col


def render(size: int, maskable: bool) -> bytearray:
    buf = bytearray(size * size * 4)
    for py in range(size):
        for px in range(size):
            r = g = b = a = 0.0
            for sy in range(SS):
                for sx in range(SS):
                    c = sample((px + (sx + 0.5) / SS) / size, (py + (sy + 0.5) / SS) / size, maskable)
                    if c:
                        r += c[0]; g += c[1]; b += c[2]; a += 1
            i = (py * size + px) * 4
            if a:
                buf[i:i + 4] = bytes((round(r / a), round(g / a), round(b / a), round(255 * a / SS / SS)))
    return buf


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size, maskable in [("icon-192.png", 192, False), ("icon-512.png", 512, False),
                                 ("maskable-192.png", 192, True), ("maskable-512.png", 512, True),
                                 ("apple-touch-icon.png", 180, True), ("favicon-32.png", 32, False)]:
        png(OUT / name, size, size, render(size, maskable))
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
