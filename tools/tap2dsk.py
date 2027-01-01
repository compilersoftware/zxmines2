#!/usr/bin/env python3
"""Convierte los ficheros de una cinta .tap en una imagen de disco +3 (.dsk) con iDSK.

  tap2dsk.py in.tap out.dsk [--name NOMBRE]

Cada pareja cabecera + datos del TAP pasa a un fichero +3DOS con el mismo tipo,
longitud y parámetros (autoarranque y variables en un programa, dirección en un
CODE), así que el programa BASIC ya tokenizado se copia tal cual. El fichero se
llama como en la cinta salvo el primero, que se llama NOMBRE (DISK por
defecto): es el que carga la opción "Loader" del menú del +3.

iDSK solo sabe formatear discos de CPC, así que el disco vacío (formato +3:
40 pistas, 9 sectores de 512 bytes numerados 1..9, pista 0 reservada) lo crea
este script. iDSK reconoce el sector 0x01 y pone el directorio en la pista 1,
como el +3. Los ficheros se importan en modo raw (-t 2), con la cabecera
PLUS3DOS ya añadida aquí; iDSK toma el nombre en disco del nombre del fichero.
(Basado en tools/zxspectrum/mkdsk.py de sokobIAn.)
"""
import argparse, os, struct, subprocess, sys, tempfile

TRACKS, SECTORS, SECTOR_SIZE = 40, 9, 512
# bloques de 1K libres: (39 pistas de datos * 9 sectores) / 2, menos 2 del directorio
FREE_BLOCKS = (TRACKS - 1) * SECTORS // 2 - 2

# ---------------------------------------------------------------- TAP
def read_tap(path):
    d = open(path, 'rb').read()
    blocks, p = [], 0
    while p < len(d):
        n = struct.unpack_from('<H', d, p)[0] if p + 2 <= len(d) else -1
        if n < 2 or p + 2 + n > len(d):
            sys.exit(f"{path}: TAP truncado")
        b = d[p + 2:p + 2 + n]
        chk = 0
        for x in b:
            chk ^= x
        if chk:
            sys.exit(f"{path}: checksum incorrecto en el bloque {len(blocks)}")
        blocks.append((b[0], b[1:-1]))             # flag, datos sin flag ni checksum
        p += 2 + n
    return blocks

def tap_files(blocks):
    """Devuelve (tipo, nombre, datos, p1, p2) de cada fichero con cabecera."""
    files, i = [], 0
    while i < len(blocks):
        flag, h = blocks[i]
        if flag != 0 or len(h) != 17 or i + 1 >= len(blocks) or blocks[i + 1][0] != 255:
            sys.exit(f"bloque {i}: se esperaba una cabecera seguida de sus datos")
        typ = h[0]
        name = h[1:11].decode('latin1').strip()
        length, p1, p2 = struct.unpack_from('<HHH', h, 11)
        data = blocks[i + 1][1]
        if len(data) != length:
            sys.exit(f"'{name}': la cabecera dice {length} bytes y hay {len(data)}")
        files.append((typ, name, data, p1, p2))
        i += 2
    return files

# ---------------------------------------------------------------- DSK vacío
def empty_plus3_dsk(out):
    img = bytearray(b'\xe5' * (TRACKS * SECTORS * SECTOR_SIZE))   # disco CP/M vacío = todo 0xE5
    # especificación de disco +3/PCW en el sector de arranque (180K, 40 pistas, 9 sect., 512 B):
    # formato 0, una cara, pistas, sectores, log2(512)-7, 1 pista reservada,
    # bloques de 1K (2^3 registros), 2 bloques de directorio, gaps de R/W y formateo
    img[0:16] = bytes([0, 0, TRACKS, SECTORS, 2, 1, 3, 2, 0x2A, 0x52, 0, 0, 0, 0, 0, 0])
    d = bytearray(b'MV - CPCEMU Disk-File\r\nDisk-Info\r\n')
    d += b'tap2dsk'.ljust(14, b'\0')
    d += bytes([TRACKS, 1]) + struct.pack('<H', 0x100 + SECTORS * SECTOR_SIZE)
    d = d.ljust(256, b'\0')
    for t in range(TRACKS):
        ti = bytearray(b'Track-Info\r\n\0').ljust(16, b'\0')
        ti += bytes([t, 0, 0, 0, 2, SECTORS, 0x4E, 0xE5])
        for r in range(1, SECTORS + 1):
            ti += bytes([t, 0, r, 2, 0, 0]) + struct.pack('<H', SECTOR_SIZE)
        d += ti.ljust(256, b'\0')
        for r in range(1, SECTORS + 1):
            i = (t * SECTORS + r - 1) * SECTOR_SIZE
            d += img[i:i + SECTOR_SIZE]
    with open(out, 'wb') as f:
        f.write(d)

# ---------------------------------------------------------------- ficheros +3
def plus3dos(typ, data, p1, p2):
    h = bytearray(128)
    h[0:8] = b'PLUS3DOS'
    h[8] = 0x1a; h[9] = 1; h[10] = 0
    struct.pack_into('<I', h, 11, 128 + len(data))
    h[15] = typ
    struct.pack_into('<HHH', h, 16, len(data), p1, p2)
    h[127] = sum(h[:127]) & 0xff
    return bytes(h) + data

def disk_name(name):
    if not name or len(name) > 8 or not name.isalnum():
        sys.exit(f"nombre de fichero +3 no válido: '{name}' (1-8 letras/números, sin extensión)")
    return name.upper()

def run(cmd, **kw):
    try:
        return subprocess.run(cmd, check=True, **kw)
    except FileNotFoundError:
        sys.exit(f"falta '{cmd[0]}' (está en la imagen Docker: make image)")
    except subprocess.CalledProcessError as e:
        sys.exit(f"'{' '.join(cmd)}' ha fallado ({e.returncode})")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('tap')
    ap.add_argument('dsk')
    ap.add_argument('--name', default='DISK')
    o = ap.parse_args()
    files = tap_files(read_tap(o.tap))
    if not files:
        sys.exit(f"{o.tap}: no hay ficheros")
    disk = {}
    for i, (typ, name, data, p1, p2) in enumerate(files):
        dn = disk_name(o.name if i == 0 else name)
        if dn in disk:
            sys.exit(f"fichero repetido en el disco: {dn}")
        disk[dn] = plus3dos(typ, data, p1, p2)
    blocks = sum(-(-len(d) // 1024) for d in disk.values())
    if blocks > FREE_BLOCKS:
        sys.exit(f"los ficheros no caben en el disco: {blocks}K > {FREE_BLOCKS}K")
    with tempfile.TemporaryDirectory() as tmp:
        empty_plus3_dsk(o.dsk)
        for name, data in disk.items():
            p = os.path.join(tmp, name)
            with open(p, 'wb') as f:
                f.write(data)
            run(['iDSK', o.dsk, '-i', p, '-t', '2', '-f'], stdout=subprocess.DEVNULL)
        run(['iDSK', o.dsk, '-l'])

if __name__ == '__main__':
    main()
