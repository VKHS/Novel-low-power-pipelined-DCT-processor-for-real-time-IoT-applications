"""Baseline JPEG encoder with an exchangeable forward DCT.

The files follow ITU-T T.81 (baseline sequential, Annex K tables, optional 4:2:0 colour) and are
read by any decoder.  Only the forward DCT changes: ``dct = None`` is the double-precision DCT,
``dct = (W, mode)`` the bit-accurate 2-D processor, and any function that maps an array of
8 x 8 blocks (pixel - 128) to orthonormal coefficients works too.  The quantisation tables are
scaled with the quality factor as in libjpeg.

``encode`` writes a file; ``bits`` returns the length of the entropy-coded data without
writing it (vectorised, for rate-distortion sweeps).
"""
from __future__ import annotations

import struct

import numpy as np

from pdct import dct2d
from pdct.reference import dct2, from_blocks, idct2, to_blocks

ZIGZAG = dct2d.zigzag(8)
ZZ = ZIGZAG[:, 0] * 8 + ZIGZAG[:, 1]                       # raster index of each scan position

Q_LUMA = np.array([
    16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56,
    14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
    49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99]).reshape(8, 8)
Q_CHROMA = np.array([
    17, 18, 24, 47, 99, 99, 99, 99, 18, 21, 26, 66, 99, 99, 99, 99, 24, 26, 56, 99, 99, 99, 99, 99,
    47, 66, 99, 99, 99, 99, 99, 99] + [99] * 32).reshape(8, 8)

# Annex K.3: number of codes of each length (1 ... 16 bits) and the symbols
DC_LUMA = ([0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0], list(range(12)))
DC_CHROMA = ([0, 3, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0], list(range(12)))
AC_LUMA = ([0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 0x7D], [
    0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06, 0x13, 0x51, 0x61, 0x07, 0x22, 0x71,
    0x14, 0x32, 0x81, 0x91, 0xA1, 0x08, 0x23, 0x42, 0xB1, 0xC1, 0x15, 0x52, 0xD1, 0xF0, 0x24, 0x33, 0x62, 0x72,
    0x82, 0x09, 0x0A, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x34, 0x35, 0x36, 0x37,
    0x38, 0x39, 0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59,
    0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7A, 0x83,
    0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9A, 0xA2, 0xA3,
    0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0xBA, 0xC2, 0xC3,
    0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9, 0xCA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0xDA, 0xE1, 0xE2,
    0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0xEA, 0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8, 0xF9, 0xFA])
AC_CHROMA = ([0, 2, 1, 2, 4, 4, 3, 4, 7, 5, 4, 4, 0, 1, 2, 0x77], [
    0x00, 0x01, 0x02, 0x03, 0x11, 0x04, 0x05, 0x21, 0x31, 0x06, 0x12, 0x41, 0x51, 0x07, 0x61, 0x71, 0x13, 0x22,
    0x32, 0x81, 0x08, 0x14, 0x42, 0x91, 0xA1, 0xB1, 0xC1, 0x09, 0x23, 0x33, 0x52, 0xF0, 0x15, 0x62, 0x72, 0xD1,
    0x0A, 0x16, 0x24, 0x34, 0xE1, 0x25, 0xF1, 0x17, 0x18, 0x19, 0x1A, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x35, 0x36,
    0x37, 0x38, 0x39, 0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58,
    0x59, 0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7A,
    0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9A,
    0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0xBA,
    0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9, 0xCA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0xDA,
    0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0xEA, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8, 0xF9, 0xFA])


def codes(table) -> dict:
    """Canonical Huffman codes: symbol -> (code, length)."""
    counts, symbols = table
    out, code, i = {}, 0, 0
    for ln, n in enumerate(counts, start=1):
        for _ in range(n):
            out[symbols[i]] = (code, ln)
            code += 1
            i += 1
        code <<= 1
    return out


CODES = {name: codes(t) for name, t in (("dc0", DC_LUMA), ("ac0", AC_LUMA), ("dc1", DC_CHROMA), ("ac1", AC_CHROMA))}
LENGTH = {name: np.array([c.get(s, (0, 0))[1] for s in range(256)]) for name, c in CODES.items()}


def quant_table(quality: int, chroma: bool = False) -> np.ndarray:
    """Annex K table scaled as in libjpeg (quality 1 ... 100)."""
    q = int(np.clip(quality, 1, 100))
    s = 5000 // q if q < 50 else 200 - 2 * q
    return np.clip(((Q_CHROMA if chroma else Q_LUMA) * s + 50) // 100, 1, 255)


def forward(blocks: np.ndarray, dct=None) -> np.ndarray:
    """Orthonormal 2-D DCT of blocks of (pixel - 128): double precision, the processor, or a function."""
    if dct is None:
        return dct2(np.asarray(blocks, dtype=float))
    if callable(dct):
        return dct(blocks)
    w, mode = dct
    return dct2d.dct2d_approx(np.asarray(blocks, dtype=np.int64), w, mode, 8)


def quantise(coef: np.ndarray, table: np.ndarray) -> np.ndarray:
    """Round to the nearest multiple of the table entry (half away from zero, as libjpeg)."""
    c = np.asarray(coef) / table
    return (np.sign(c) * np.floor(np.abs(c) + 0.5)).astype(np.int64)


def plane_blocks(plane: np.ndarray) -> np.ndarray:
    return to_blocks(dct2d.pad_to(np.asarray(plane, dtype=np.int64), 8) - 128, 8)


def decode_plane(q: np.ndarray, table: np.ndarray, shape) -> np.ndarray:
    """What a double-precision decoder returns for one plane (8 bits)."""
    img = from_blocks(idct2(q * table)) + 128.0
    return np.clip(np.round(img), 0, 255).astype(np.uint8)[: shape[0], : shape[1]]


# ============================================================================ length of the entropy-coded data
def _size(v: np.ndarray) -> np.ndarray:
    """Number of bits of |v| (the JPEG size category)."""
    return np.ceil(np.log2(np.abs(v) + 1)).astype(np.int64)


def bits(q: np.ndarray, chroma: bool = False) -> int:
    """Bits that the Huffman coder writes for one plane of quantised blocks (by, bx, 8, 8)."""
    z = q.reshape(-1, 64)[:, ZZ]
    t = "1" if chroma else "0"
    dc = np.diff(z[:, 0], prepend=0)
    s = _size(dc)
    total = int((LENGTH["dc" + t][s] + s).sum())
    b, pos = np.nonzero(z[:, 1:])
    pos = pos + 1
    if len(b):
        prev = np.where(np.concatenate([[True], b[1:] != b[:-1]]), 0, np.concatenate([[0], pos[:-1]]))
        run = pos - prev - 1
        s = _size(z[b, pos])
        ac = LENGTH["ac" + t]
        total += int((ac[(run % 16) << 4 | s] + s + (run // 16) * ac[0xF0]).sum())
    last = np.where(np.any(z[:, 1:] != 0, axis=1), 63 - np.argmax(z[:, :0:-1] != 0, axis=1), 0)
    return total + int((last < 63).sum()) * int(LENGTH["ac" + t][0])


# ============================================================================ file
class _Writer:
    def __init__(self):
        self.out, self.acc, self.n = bytearray(), 0, 0

    def put(self, code: int, length: int) -> None:
        self.acc = (self.acc << length) | code
        self.n += length
        while self.n >= 8:
            self.n -= 8
            byte = (self.acc >> self.n) & 0xFF
            self.out.append(byte)
            if byte == 0xFF:
                self.out.append(0)
        self.acc &= (1 << self.n) - 1

    def flush(self) -> bytes:
        if self.n:
            self.put((1 << (8 - self.n)) - 1, 8 - self.n)
        return bytes(self.out)


def _block(w: _Writer, z, pred: int, t: str) -> int:
    dc, ac = CODES["dc" + t], CODES["ac" + t]

    def value(v):
        s = int(abs(v)).bit_length()
        return s, (v if v >= 0 else v + (1 << s) - 1)
    d = int(z[0]) - pred
    s, v = value(d)
    w.put(*dc[s])
    if s:
        w.put(v, s)
    run = 0
    for c in z[1:]:
        c = int(c)
        if c == 0:
            run += 1
            continue
        while run > 15:
            w.put(*ac[0xF0])
            run -= 16
        s, v = value(c)
        w.put(*ac[run << 4 | s])
        w.put(v, s)
        run = 0
    if run:
        w.put(*ac[0])
    return int(z[0])


def _segment(marker: int, data: bytes) -> bytes:
    return struct.pack(">BBH", 0xFF, marker, len(data) + 2) + data


def rgb_to_ycc(rgb: np.ndarray) -> list[np.ndarray]:
    r, g, b = (np.asarray(rgb, dtype=float)[..., i] for i in range(3))
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = -0.168735892 * r - 0.331264108 * g + 0.5 * b + 128
    cr = 0.5 * r - 0.418687589 * g - 0.081312411 * b + 128
    return [y, cb, cr]


def _subsample(p: np.ndarray) -> np.ndarray:
    p = np.pad(p, ((0, p.shape[0] % 2), (0, p.shape[1] % 2)), mode="edge")
    return (p[0::2, 0::2] + p[1::2, 0::2] + p[0::2, 1::2] + p[1::2, 1::2]) / 4


def encode(img: np.ndarray, quality: int = 75, dct=None, subsample: bool = True, planes_dct=None) -> bytes:
    """JPEG file of a grey (H, W) or colour (H, W, 3) 8-bit picture.

    ``planes_dct``: optional list with the coefficient blocks of each plane (orthonormal scale),
    for coefficients that come from somewhere else, e.g. from an RTL simulation.
    """
    img = np.asarray(img)
    colour = img.ndim == 3
    h, w = img.shape[:2]
    if colour:
        y, cb, cr = rgb_to_ycc(img)
        planes = [y, _subsample(cb), _subsample(cr)] if subsample else [y, cb, cr]
        planes = [np.clip(np.round(p), 0, 255).astype(np.int64) for p in planes]
    else:
        planes = [img.astype(np.int64)]
    f = 2 if colour and subsample else 1                    # luma blocks per MCU and direction
    tables = [quant_table(quality), quant_table(quality, True)]
    mh, mw = -(-h // (8 * f)), -(-w // (8 * f))             # MCUs
    q = []
    for i, p in enumerate(planes):
        k = f if i == 0 else 1
        p = np.pad(p, ((0, mh * 8 * k - p.shape[0]), (0, mw * 8 * k - p.shape[1])), mode="edge")
        c = forward(to_blocks(p - 128, 8), dct) if planes_dct is None else planes_dct[i]
        q.append(quantise(c, tables[i > 0]).reshape(mh * k, mw * k, 64)[:, :, ZZ])
    wr, pred = _Writer(), [0] * len(planes)
    for my in range(mh):
        for mx in range(mw):
            for i, z in enumerate(q):
                k = f if i == 0 else 1
                for dy in range(k):
                    for dx in range(k):
                        pred[i] = _block(wr, z[my * k + dy, mx * k + dx], pred[i], "1" if i else "0")
    out = b"\xFF\xD8" + _segment(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0")
    for i in range(2 if colour else 1):
        out += _segment(0xDB, bytes([i]) + bytes(int(v) for v in tables[i].reshape(-1)[ZZ]))
    comp = b"".join(bytes([i + 1, (f << 4 | f) if i == 0 else 0x11, int(i > 0)]) for i in range(len(planes)))
    out += _segment(0xC0, struct.pack(">BHHB", 8, h, w, len(planes)) + comp)
    for i, (dc, ac) in enumerate(((DC_LUMA, AC_LUMA), (DC_CHROMA, AC_CHROMA))[: 2 if colour else 1]):
        out += _segment(0xC4, bytes([i]) + bytes(dc[0]) + bytes(dc[1]))
        out += _segment(0xC4, bytes([0x10 | i]) + bytes(ac[0]) + bytes(ac[1]))
    scan = bytes([len(planes)]) + b"".join(bytes([i + 1, 0x11 * int(i > 0)]) for i in range(len(planes))) + b"\0\x3F\0"
    return out + _segment(0xDA, scan) + wr.flush() + b"\xFF\xD9"
