#!/usr/bin/env python3
"""Draw icon.png for the Shake Pop creation: a striped popcorn carton with kernels popping out.

No third-party dependencies (no Pillow): writes the PNG directly with zlib/struct,
so it runs on any python3 (3.9 or newer).
"""
import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))

BG = (18, 13, 8)
CARTON = (179, 42, 42)
CARTON_DARK = (122, 31, 31)
STRIPE = (200, 52, 52)
KERNEL_WHITE = (255, 247, 223)
KERNEL_YELLOW = (255, 204, 51)
RIM = (201, 147, 18)

SIZE = 256


def write_png(path, pixels, w, h):
    """pixels: flat list of (r,g,b) of length w*h."""
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            r, g, b = pixels[y * w + x]
            raw += bytes((r, g, b))
    def chunk(kind, payload):
        c = struct.pack(">I", len(payload)) + kind + payload
        return c + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    px = [BG] * (SIZE * SIZE)

    def rect(x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(SIZE, y1)):
            for x in range(max(0, x0), min(SIZE, x1)):
                px[y * SIZE + x] = c

    def disc(cx, cy, r, c):
        r2 = r * r
        for y in range(max(0, cy - r), min(SIZE, cy + r + 1)):
            for x in range(max(0, cx - r), min(SIZE, cx + r + 1)):
                dx, dy = x - cx, y - cy
                if dx * dx + dy * dy <= r2:
                    px[y * SIZE + x] = c

    # carton: tapered box, top at y=124, bottom at y=232
    top, bot = 124, 232
    for y in range(top, bot):
        f = (y - top) / (bot - top)
        half = int(96 - f * 22)
        for x in range(128 - half, 128 + half):
            # vertical stripes
            band = ((x - 128 + 96) // 24) % 2
            px[y * SIZE + x] = STRIPE if band == 0 else CARTON
    # darker rim across the top
    rect(30, top - 8, 226, top + 4, RIM)
    rect(30, top - 8, 226, top - 4, CARTON_DARK)

    # kernels popping out of the top
    for cx, cy, r in [(78, 92, 30), (128, 66, 34), (178, 92, 30), (104, 112, 22), (154, 112, 22)]:
        disc(cx + 3, cy + 3, r, CARTON_DARK)  # soft shadow
    for cx, cy, r in [(78, 92, 30), (128, 66, 34), (178, 92, 30), (104, 112, 22), (154, 112, 22)]:
        disc(cx, cy, r, KERNEL_WHITE)
        disc(cx - r // 5, cy - r // 5, max(2, r // 2), KERNEL_YELLOW)

    # a couple of kernels flying up
    for cx, cy, r in [(52, 44, 10), (206, 40, 9), (128, 18, 8)]:
        disc(cx, cy, r, KERNEL_WHITE)
        disc(cx, cy, max(2, r // 2), KERNEL_YELLOW)

    write_png(os.path.join(HERE, "icon.png"), px, SIZE, SIZE)
    print("icon.png      %dx%d" % (SIZE, SIZE))


if __name__ == "__main__":
    main()
