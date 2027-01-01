#!/usr/bin/env python3
"""Convierte una cinta .tap en .tzx.

  tap2tzx.py in.tap out.tzx [--pause MS]

Cada bloque del TAP pasa a un bloque TZX de velocidad estándar (ID 0x10) con
una pausa de MS milisegundos detrás (1000 por defecto). El último bloque no
lleva pausa.
"""
import argparse, struct, sys

def read_tap(path):
    d = open(path, 'rb').read()
    blocks, p = [], 0
    while p < len(d):
        if p + 2 > len(d):
            sys.exit(f"{path}: TAP truncado")
        n = struct.unpack_from('<H', d, p)[0]
        if p + 2 + n > len(d):
            sys.exit(f"{path}: TAP truncado")
        blocks.append(d[p + 2:p + 2 + n])
        p += 2 + n
    return blocks

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('tap')
    ap.add_argument('tzx')
    ap.add_argument('--pause', type=int, default=1000)
    o = ap.parse_args()
    blocks = read_tap(o.tap)
    out = bytearray(b'ZXTape!\x1a\x01\x14')            # TZX v1.20
    for i, b in enumerate(blocks):
        pause = o.pause if i < len(blocks) - 1 else 0
        out += b'\x10' + struct.pack('<HH', pause, len(b)) + b
    with open(o.tzx, 'wb') as f:
        f.write(out)

if __name__ == '__main__':
    main()
