#!/usr/bin/env python3
"""Make the r1 creations QR for flap from the public https address.

usage: python3 make_qr.py https://<name>.trycloudflare.com

Writes, next to this script:
  qr.png          the code the r1 scans in creations > add via QR code
  qr-payload.json the JSON inside the code (title, url, description, iconUrl, themeColor)
  url.txt         the public address the code points at

The QR holds the creations install JSON that rabbit's own QR generator produces:
{"title","url","description","iconUrl","themeColor"}.

This file has no third-party dependencies: it carries a small QR encoder
(byte mode, error correction L, versions 1-16) and a PNG writer, so it runs on
any python3 (3.9 or newer, including the macOS /usr/bin/python3).
"""
import json
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))

# --- QR tables: error correction L, versions 1-16 ---------------------------
# version: [(block count, total codewords, data codewords), ...]
RS_BLOCKS_L = {
    1: [(1, 26, 19)],
    2: [(1, 44, 34)],
    3: [(1, 70, 55)],
    4: [(1, 100, 80)],
    5: [(1, 134, 108)],
    6: [(2, 86, 68)],
    7: [(2, 98, 78)],
    8: [(2, 121, 97)],
    9: [(2, 146, 116)],
    10: [(2, 86, 68), (2, 87, 69)],
    11: [(4, 101, 81)],
    12: [(2, 116, 92), (2, 117, 93)],
    13: [(4, 133, 107)],
    14: [(3, 145, 115), (1, 146, 116)],
    15: [(5, 109, 87), (1, 110, 88)],
    16: [(5, 122, 98), (1, 123, 99)],
}

ALIGN_CENTERS = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
    7: [6, 22, 38],
    8: [6, 24, 42],
    9: [6, 26, 46],
    10: [6, 28, 50],
    11: [6, 30, 54],
    12: [6, 32, 58],
    13: [6, 34, 62],
    14: [6, 26, 46, 66],
    15: [6, 26, 48, 70],
    16: [6, 26, 50, 74],
}

# --- GF(256) arithmetic, primitive polynomial 0x11D -------------------------
GF_EXP = [0] * 512
GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    GF_EXP[_i] = _x
    GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    GF_EXP[_i] = GF_EXP[_i - 255]


def gf_mul(a, b):
    if a == 0 or b == 0:
        return 0
    return GF_EXP[GF_LOG[a] + GF_LOG[b]]


def _rs_generator(degree):
    g = [1]
    for i in range(degree):
        ng = [0] * (len(g) + 1)
        for j, c in enumerate(g):
            ng[j] ^= c
            ng[j + 1] ^= gf_mul(c, GF_EXP[i])
        g = ng
    return g


def _rs_ecc(data, degree):
    g = _rs_generator(degree)
    rem = [0] * degree
    for d in data:
        factor = d ^ rem[0]
        rem = rem[1:] + [0]
        if factor:
            for j in range(degree):
                rem[j] ^= gf_mul(g[j + 1], factor)
    return rem


# --- data encoding -----------------------------------------------------------
def _data_codewords(version):
    return sum(count * data for count, _total, data in RS_BLOCKS_L[version])


def _choose_version(nbytes):
    for v in sorted(RS_BLOCKS_L):
        count_bits = 8 if v <= 9 else 16
        if 4 + count_bits + 8 * nbytes <= _data_codewords(v) * 8:
            return v
    raise ValueError("payload too long for this QR encoder (%d bytes)" % nbytes)


def _encode_data(data, version):
    bits = []

    def add(value, n):
        for i in range(n - 1, -1, -1):
            bits.append((value >> i) & 1)

    add(0b0100, 4)  # byte mode
    add(len(data), 8 if version <= 9 else 16)
    for b in data:
        add(b, 8)

    capacity = _data_codewords(version) * 8
    add(0, min(4, capacity - len(bits)))
    while len(bits) % 8:
        bits.append(0)

    codewords = [int("".join(str(b) for b in bits[i:i + 8]), 2) for i in range(0, len(bits), 8)]
    pads = (0xEC, 0x11)
    k = 0
    while len(codewords) < capacity // 8:
        codewords.append(pads[k % 2])
        k += 1
    return codewords


def _interleave(codewords, version):
    blocks = []
    pos = 0
    for count, total, data_len in RS_BLOCKS_L[version]:
        for _ in range(count):
            chunk = codewords[pos:pos + data_len]
            pos += data_len
            blocks.append((chunk, _rs_ecc(chunk, total - data_len)))
    out = []
    longest = max(len(b[0]) for b in blocks)
    for i in range(longest):
        for data, _ecc in blocks:
            if i < len(data):
                out.append(data[i])
    ecc_len = len(blocks[0][1])
    for i in range(ecc_len):
        for _data, ecc in blocks:
            out.append(ecc[i])
    return out


# --- matrix construction -----------------------------------------------------
def _format_bits(mask):
    # error correction L = 01
    data = (0b01 << 3) | mask
    rem = data << 10
    for i in range(4, -1, -1):
        if (rem >> (i + 10)) & 1:
            rem ^= 0x537 << i
    return ((data << 10) | rem) ^ 0x5412


def _version_bits(version):
    rem = version << 12
    for i in range(5, -1, -1):
        if (rem >> (i + 12)) & 1:
            rem ^= 0x1F25 << i
    return (version << 12) | rem


MASKS = (
    lambda r, c: (r + c) % 2 == 0,
    lambda r, c: r % 2 == 0,
    lambda r, c: c % 3 == 0,
    lambda r, c: (r + c) % 3 == 0,
    lambda r, c: (r // 2 + c // 3) % 2 == 0,
    lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
    lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
    lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0,
)


def _blank_matrix(version, codewords):
    size = 17 + 4 * version
    m = [[0] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def put(r, c, v):
        m[r][c] = v
        func[r][c] = True

    # finder patterns + separators
    for r0, c0 in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    dark = (
                        0 <= dr <= 6 and 0 <= dc <= 6
                        and (dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4))
                    )
                    put(r, c, 1 if dark else 0)

    # timing patterns
    for i in range(8, size - 8):
        bit = 1 if i % 2 == 0 else 0
        put(6, i, bit)
        put(i, 6, bit)

    # alignment patterns
    centers = ALIGN_CENTERS[version]
    for r in centers:
        for c in centers:
            if (r <= 8 and c <= 8) or (r <= 8 and c >= size - 9) or (r >= size - 9 and c <= 8):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    put(r + dr, c + dc, 1 if dark else 0)

    # dark module
    put(4 * version + 9, 8, 1)

    # reserve format info areas (timing module at row/col 6 is not format info)
    for i in list(range(6)) + [7, 8]:
        put(i, 8, 0)
        put(8, i, 0)
    for i in range(7):
        put(size - 7 + i, 8, 0)
    for i in range(8):
        put(8, size - 8 + i, 0)

    # reserve version info areas
    if version >= 7:
        for i in range(18):
            a = size - 11 + i % 3
            b = i // 3
            put(a, b, 0)
            put(b, a, 0)

    # place data bits in the zigzag
    bits = []
    for cw in codewords:
        for i in range(7, -1, -1):
            bits.append((cw >> i) & 1)
    bit_idx = 0
    upward = True
    col = size - 1
    while col >= 1:
        if col == 6:
            col -= 1
        for k in range(size):
            r = size - 1 - k if upward else k
            for c in (col, col - 1):
                if not func[r][c]:
                    m[r][c] = bits[bit_idx] if bit_idx < len(bits) else 0
                    bit_idx += 1
        upward = not upward
        col -= 2
    if bit_idx < len(bits):
        raise RuntimeError("QR data did not fit the matrix")
    return m, func


def _penalty(m):
    size = len(m)
    score = 0
    # rule 1: runs of 5+
    for line in list(m) + [[m[r][c] for r in range(size)] for c in range(size)]:
        run = 1
        for i in range(1, size):
            if line[i] == line[i - 1]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    # rule 2: 2x2 blocks
    for r in range(size - 1):
        for c in range(size - 1):
            v = m[r][c]
            if v == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                score += 3
    # rule 3: finder-like pattern with 4 light modules on one side
    pat_a = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
    pat_b = [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    for line in list(m) + [[m[r][c] for r in range(size)] for c in range(size)]:
        for i in range(size - 10):
            window = line[i:i + 11]
            if window == pat_a or window == pat_b:
                score += 40
    # rule 4: dark/light balance
    dark = sum(sum(row) for row in m)
    total = size * size
    k = abs(dark * 100 // total - 50) // 5
    score += k * 10
    return score


def qr_matrix(data):
    """Return a list of rows (0/1) for the QR code of bytes `data`."""
    version = _choose_version(len(data))
    codewords = _interleave(_encode_data(data, version), version)
    base, func = _blank_matrix(version, codewords)
    size = len(base)

    best = None
    best_score = None
    for mask_id, mask in enumerate(MASKS):
        m = [row[:] for row in base]
        for r in range(size):
            for c in range(size):
                if not func[r][c] and mask(r, c):
                    m[r][c] ^= 1
        # format info
        fbits = _format_bits(mask_id)
        for i in range(6):
            m[i][8] = (fbits >> i) & 1
        m[7][8] = (fbits >> 6) & 1
        m[8][8] = (fbits >> 7) & 1
        m[8][7] = (fbits >> 8) & 1
        for i in range(9, 15):
            m[8][14 - i] = (fbits >> i) & 1
        for i in range(8):
            m[8][size - 1 - i] = (fbits >> i) & 1
        for i in range(8, 15):
            m[size - 15 + i][8] = (fbits >> i) & 1
        # version info
        if version >= 7:
            vbits = _version_bits(version)
            for i in range(18):
                bit = (vbits >> i) & 1
                a = size - 11 + i % 3
                b = i // 3
                m[a][b] = bit
                m[b][a] = bit
        s = _penalty(m)
        if best_score is None or s < best_score:
            best_score = s
            best = m
    return best


# --- PNG output ---------------------------------------------------------------
def _png_chunk(kind, payload):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def write_png_gray(path, rows):
    """rows: list of bytes/bytearrays of 0-255 gray values, all the same width."""
    height = len(rows)
    width = len(rows[0])
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
        + _png_chunk(b"IDAT", zlib.compress(raw, 9))
        + _png_chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)


def write_qr_png(path, matrix, box_size=12, border=3):
    size = len(matrix)
    width = (size + 2 * border) * box_size
    white_row = bytes([255]) * width
    rows = []
    for _ in range(border * box_size):
        rows.append(white_row)
    for row in matrix:
        line = bytearray()
        line += bytes([255]) * (border * box_size)
        for v in row:
            line += bytes([0 if v else 255]) * box_size
        line += bytes([255]) * (border * box_size)
        for _ in range(box_size):
            rows.append(bytes(line))
    for _ in range(border * box_size):
        rows.append(white_row)
    write_png_gray(path, rows)
    return width


def main():
    if len(sys.argv) < 2:
        print("usage: python3 make_qr.py https://<public-host>")
        sys.exit(2)
    url = sys.argv[1].strip().rstrip("/")
    if not url.startswith("https://"):
        print("the r1 creations add-by-QR expects an https address; got: " + url)
        sys.exit(2)

    payload = {
        "title": "Shake Pop",
        "url": url + "/",
        "description": "shake the r1 to pop three kernels a shake. clear the box for a bonus. twenty seconds a round.",
        "iconUrl": url + "/icon.png",
        "themeColor": "#ffcc33",
    }
    data = json.dumps(payload, separators=(",", ":"))

    matrix = qr_matrix(data.encode("utf-8"))
    width = write_qr_png(os.path.join(HERE, "qr.png"), matrix, box_size=12, border=3)

    with open(os.path.join(HERE, "qr-payload.json"), "w") as f:
        f.write(data + "\n")
    with open(os.path.join(HERE, "url.txt"), "w") as f:
        f.write(url + "\n")

    print("qr.png        the code for the r1 (creations > add via QR code), %dx%d" % (width, width))
    print("public url    " + url + "/")
    print("payload       " + data)


if __name__ == "__main__":
    main()
