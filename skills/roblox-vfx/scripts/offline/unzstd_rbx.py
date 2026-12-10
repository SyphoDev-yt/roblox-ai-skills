"""Rewrite a Roblox binary file so every chunk is stored uncompressed.

Lune 0.8.9 (rbx_binary) reads LZ4 and raw chunks but not zstd ones, which newer Studio writes.
Chunk header: name[4] compressed_len u32, uncompressed_len u32, reserved[4]; compressed_len == 0 means raw.
usage: python -P unzstd_rbx.py <in> <out>
"""
import struct
import sys

import zstandard

MAGIC = b"<roblox!\x89\xff\x0d\x0a\x1a\x0a"
ZSTD = b"\x28\xb5\x2f\xfd"
# properties old rbx_binary cannot type (dropped: they take their defaults)
DROP = {"Tags"}


def lz4_block(src: bytes, out_len: int) -> bytes:
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        tok = src[i]; i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1
                lit += b
                if b != 255:
                    break
        out += src[i:i + lit]; i += lit
        if i >= n:
            break
        off = src[i] | (src[i + 1] << 8); i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        start = len(out) - off
        for k in range(ml):
            out.append(out[start + k])
    assert len(out) == out_len, (len(out), out_len)
    return bytes(out)


def main(src, dst):
    data = open(src, "rb").read()
    assert data[:14] == MAGIC, "not a Roblox binary file"
    head = data[:32]  # magic 14 + version 2 + classes 4 + instances 4 + reserved 8
    pos = 32
    out = bytearray(head)
    nz = nl = nr = nd = 0
    while pos < len(data):
        name = data[pos:pos + 4]
        clen, ulen = struct.unpack_from("<II", data, pos + 4)
        pos += 16
        if clen == 0:
            body = data[pos:pos + ulen]; pos += ulen; nr += 1
        else:
            blob = data[pos:pos + clen]; pos += clen
            if blob[:4] == ZSTD:
                body = zstandard.ZstdDecompressor().decompress(blob, max_output_size=ulen); nz += 1
            else:
                body = lz4_block(blob, ulen); nl += 1
            assert len(body) == ulen
        if name == b"PROP":
            ln = struct.unpack_from("<I", body, 4)[0]
            if body[8:8 + ln].decode("latin1") in DROP:
                nd += 1
                continue
        out += name + struct.pack("<II", 0, len(body)) + b"\x00" * 4 + body
        if name == b"END\x00":
            break
    open(dst, "wb").write(out)
    print(f"{src.split('/')[-1]}: zstd={nz} lz4={nl} raw={nr} dropped={nd} -> {len(out)} bytes")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
