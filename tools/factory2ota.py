#!/usr/bin/env python3
"""Convert an ESPHome "modern"/factory .bin into a "legacy"/OTA .bin.

The factory image is a full flash image (bootloader + partition table +
otadata + app). The OTA image is only the app. This script reads the
partition table, finds the first app partition, and cuts the app image
out at its exact length (segments + checksum + optional SHA-256).

Usage:  python3 tools/factory2ota.py firmware.factory.bin [firmware.ota.bin]
"""
import hashlib
import struct
import sys

PART_TABLE_OFFSETS = (0x8000, 0x9000, 0xA000, 0xB000, 0xC000)  # 0x8000 is the default
APP_MAGIC = 0xE9
DESC_MAGIC = 0xABCD5432


def find_app_offset(img: bytes) -> int:
    for pt in PART_TABLE_OFFSETS:
        if img[pt:pt + 2] != b"\xaa\x50":
            continue
        apps = []
        for i in range(pt, pt + 0xC00, 32):
            entry = img[i:i + 32]
            if entry[:2] != b"\xaa\x50":
                break
            ptype, subtype, offset, size = struct.unpack("<BBII", entry[2:12])
            label = entry[12:28].split(b"\0")[0].decode(errors="replace")
            if ptype == 0:  # app
                apps.append((subtype, offset, size, label))
        if apps:
            # factory (0x00) first, otherwise ota_0 (0x10)
            subtype, offset, size, label = sorted(apps)[0]
            print(f"partition table @0x{pt:x}: app '{label}' @0x{offset:x}")
            return offset
    raise SystemExit("No partition table found — is this already an OTA image?")


def app_image_length(img: bytes, start: int) -> int:
    if img[start] != APP_MAGIC:
        raise SystemExit(f"No app image magic (0xE9) at 0x{start:x}")
    seg_count = img[start + 1]
    hash_appended = img[start + 23] == 1
    pos = start + 24
    checksum = 0xEF
    for _ in range(seg_count):
        _addr, length = struct.unpack("<II", img[pos:pos + 8])
        data = img[pos + 8:pos + 8 + length]
        for b in data:
            checksum ^= b
        pos += 8 + length
    end = (pos // 16 + 1) * 16          # pad so the checksum byte ends a 16-byte block
    if img[end - 1] != checksum:
        raise SystemExit("App image checksum mismatch — file is truncated or corrupt")
    if hash_appended:
        digest = img[end:end + 32]
        if hashlib.sha256(img[start:end]).digest() != digest:
            raise SystemExit("App image SHA-256 mismatch — file is truncated or corrupt")
        end += 32
    return end - start


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) == 3 else (
        src.replace(".factory.bin", ".ota.bin") if ".factory.bin" in src else src + ".ota.bin")
    img = open(src, "rb").read()

    if img[0] == APP_MAGIC and struct.unpack("<I", img[32:36])[0] == DESC_MAGIC:
        raise SystemExit("This already looks like an OTA (legacy) image.")

    start = find_app_offset(img)
    length = app_image_length(img, start)
    app = img[start:start + length]

    desc = app[32:32 + 256]
    if struct.unpack("<I", desc[:4])[0] == DESC_MAGIC:
        name = desc[48:80].split(b"\0")[0].decode(errors="replace")
        ver = desc[16:48].split(b"\0")[0].decode(errors="replace")
        print(f"project_name: {name}   version: {ver}")

    open(dst, "wb").write(app)
    print(f"wrote {dst} ({length} bytes, checksum and SHA-256 verified)")


if __name__ == "__main__":
    main()
