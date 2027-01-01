#!/usr/bin/env python3
"""Convierte una pantalla PNG de 256x192 en un .scr de ZX Spectrum (6912 bytes).

  png2scr.py in.png out.scr

Cada celda de 8x8 se reduce a dos colores (tinta y papel) de la paleta del
Spectrum; avisa si alguna celda tenía más colores o mezclaba brillo.
"""
import argparse, sys

def png2scr(png, out):
    from PIL import Image
    im = Image.open(png).convert('RGB')
    if im.size != (256, 192):
        sys.exit(f"{png}: debe ser 256x192 (es {im.size[0]}x{im.size[1]})")
    px = im.load()

    def rgb(i, bright):                      # bit0=azul bit1=rojo bit2=verde
        v = 255 if bright else 0xCD
        return (v if i & 2 else 0, v if i & 4 else 0, v if i & 1 else 0)
    cands = [((0, 0, 0), 0, 0)] + [(rgb(i, b), i, b) for b in (0, 1) for i in range(1, 8)]

    def nearest(p):
        return min(cands, key=lambda c: sum((a - b) ** 2 for a, b in zip(c[0], p)))

    bitmap = bytearray(6144)
    attrs = bytearray(768)
    bad = mixed = 0
    for cy in range(24):
        for cx in range(32):
            cell = [[nearest(px[cx * 8 + x, cy * 8 + y]) for x in range(8)] for y in range(8)]
            cnt = {}
            for row in cell:
                for c in row:
                    cnt[c[1]] = cnt.get(c[1], 0) + 1
            order = sorted(cnt, key=lambda k: -cnt[k])
            paper = order[0]
            ink = order[1] if len(order) > 1 else paper
            if len(order) > 2:
                bad += 1
            brs = {c[2] for row in cell for c in row if c[1] != 0}
            if len(brs) > 1:
                mixed += 1
            bright = 1 if 1 in brs else 0
            for y in range(8):
                byte = 0
                for x in range(8):
                    c = cell[y][x]
                    if c[1] == ink and c[1] != paper:
                        bit = 1
                    elif c[1] == paper:
                        bit = 0
                    else:   # tercer color: el más cercano
                        d = lambda i: sum((a - b) ** 2 for a, b in zip(rgb(i, bright), rgb(c[1], c[2])))
                        bit = 1 if d(ink) < d(paper) else 0
                    byte = (byte << 1) | bit
                Y = cy * 8 + y
                bitmap[((Y & 0xC0) << 5) | ((Y & 7) << 8) | ((Y & 0x38) << 2) | cx] = byte
            attrs[cy * 32 + cx] = (bright << 6) | (paper << 3) | ink
    if bad:
        print(f"AVISO: {bad} celdas 8x8 con más de 2 colores (se aproximan)", file=sys.stderr)
    if mixed:
        print(f"AVISO: {mixed} celdas mezclan brillo y no brillo", file=sys.stderr)
    open(out, 'wb').write(bitmap + attrs)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('png'); ap.add_argument('out')
    o = ap.parse_args()
    png2scr(o.png, o.out)

if __name__ == '__main__':
    main()
