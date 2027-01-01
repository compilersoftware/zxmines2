#!/usr/bin/env python3
"""Convierte un .scr de ZX Spectrum (6912 bytes) en un PNG de 256x192.

  scr2png.py in.scr out.png

Usa la misma paleta que png2scr.py (0xCD sin brillo, 0xFF con brillo), así que
png2scr.py devuelve una pantalla que se ve igual. El FLASH no se representa
(avisa si lo hay).
"""
import argparse, sys

def rgb(i, bright):                          # bit0=azul bit1=rojo bit2=verde
    v = 255 if bright else 0xCD
    return (v if i & 2 else 0, v if i & 4 else 0, v if i & 1 else 0)

def scr2png(scr, out):
    from PIL import Image
    d = open(scr, 'rb').read()
    if len(d) != 6912:
        sys.exit(f"{scr}: debe tener 6912 bytes (tiene {len(d)})")
    im = Image.new('RGB', (256, 192))
    px = im.load()
    flash = 0
    for Y in range(192):
        for cx in range(32):
            byte = d[((Y & 0xC0) << 5) | ((Y & 7) << 8) | ((Y & 0x38) << 2) | cx]
            attr = d[6144 + (Y >> 3) * 32 + cx]
            flash += bool(attr & 0x80) and (Y & 7) == 0
            bright = (attr >> 6) & 1
            ink, paper = rgb(attr & 7, bright), rgb((attr >> 3) & 7, bright)
            for x in range(8):
                px[cx * 8 + x, Y] = ink if byte & (0x80 >> x) else paper
    if flash:
        print(f"AVISO: {flash} celdas con FLASH (no se representa)", file=sys.stderr)
    im.save(out)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('scr'); ap.add_argument('out')
    o = ap.parse_args()
    scr2png(o.scr, o.out)

if __name__ == '__main__':
    main()
