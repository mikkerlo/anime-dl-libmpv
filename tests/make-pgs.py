"""Writes a Blu-ray (PGS) subtitle: a white box from 0.2 s to 3.8 s. No free
encoder for the format exists. Usage: make-pgs.py <out.sup>"""
import struct, sys

X, Y, W, H = 100, 120, 120, 40


def segment(kind, seconds, body):
    pts = int(seconds * 90000)
    return b"PG" + struct.pack(">IIBH", pts, 0, kind, len(body)) + body


def composition(number, objects):
    head = struct.pack(">HHBHBBBB", 320, 180, 0x10, number, 0x80, 0, 0, len(objects))
    return head + b"".join(struct.pack(">HBBHH", 0, 0, 0, x, y) for x, y in objects)


window = struct.pack(">BBHHHH", 1, 0, X, Y, W, H)
palette = bytes([0, 0]) + bytes([1, 235, 128, 128, 255])
line = bytes([0, 0xC0 | W >> 8, W & 255, 1, 0, 0])
pixels = struct.pack(">HH", W, H) + line * H
picture = struct.pack(">HBB", 0, 0, 0xC0) + len(pixels).to_bytes(3, "big") + pixels
with open(sys.argv[1], "wb") as out:
    for kind, body in ((0x16, composition(0, [(X, Y)])), (0x17, window), (0x14, palette), (0x15, picture), (0x80, b"")):
        out.write(segment(kind, 0.2, body))
    for kind, body in ((0x16, composition(1, [])), (0x17, window), (0x80, b"")):
        out.write(segment(kind, 3.8, body))
