#!/usr/bin/env python3
"""Convierte un fichero binario en una cinta .tap con un único bloque CODE.

  bin2tap.py in.bin out.tap --addr DIRECCION [--name NOMBRE]

El bloque lleva su cabecera (tipo 3, CODE) con el nombre NOMBRE (hasta 10
caracteres; por defecto, el del fichero sin extensión) y la dirección de carga
DIRECCION. Con --addr 16384 y 6912 bytes es un SCREEN$.
"""
import argparse, os, struct, sys

def block(flag, data):
    b = bytes([flag]) + data
    chk = 0
    for x in b:
        chk ^= x
    b += bytes([chk])
    return struct.pack('<H', len(b)) + b

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('bin')
    ap.add_argument('tap')
    ap.add_argument('--addr', type=lambda s: int(s, 0), required=True)
    ap.add_argument('--name')
    o = ap.parse_args()
    data = open(o.bin, 'rb').read()
    name = o.name if o.name is not None else os.path.splitext(os.path.basename(o.bin))[0]
    if not name or len(name) > 10 or not name.isascii():
        sys.exit(f"nombre de bloque no válido: '{name}' (1-10 caracteres ASCII)")
    if not 0 < len(data) <= 0x10000 - o.addr:
        sys.exit(f"{o.bin}: {len(data)} bytes no caben a partir de {o.addr}")
    header = bytes([3]) + name.ljust(10).encode('ascii') + struct.pack('<HHH', len(data), o.addr, 32768)
    with open(o.tap, 'wb') as f:
        f.write(block(0, header) + block(255, data))

if __name__ == '__main__':
    main()
