# -*- coding: utf-8 -*-
"""notas_baile.py (ficha 178) — convierte un chart de modo normal en frases de Modo Baile (Club).

Las notas son GENERADAS: no son las oficiales, que NO CONSTAN. El cliente recibe un pool de frases por nivel (1..9) y
elige una en cada compas; por eso el chart normal no fija el ritmo del baile, solo la posicion horizontal de las notas.

Uso suelto:  python -B servidor/notas_baile.py datos/charts/50.bin 16706
"""
import random
import struct
import sys
import zlib

NIVELES = range(1, 10)
FRASES_POR_NIVEL = 8
MAX_FRASES, MAX_COMPRIMIDA = 0x168, 0x200   # topes LEIDOS en el cliente ALL Star
XS = [70, 172, 274, 376, 478, 580]          # la zona de notas empieza en (ancho/2 - 326, alto - 294)
YS = [50, 130, 210]
REGISTRO = 6                                # [u16 tick][u8 columna][u8 tipo][u16 extra]


def columnas(chart):
    """La columna de cada nota de un chart normal, en orden (sin los registros de tipo 5).

    Chart = [u32 N][N x (u32 tick, float BPM)] + zlib de los registros; N > 1 en las canciones con cambios de BPM."""
    crudo = zlib.decompress(chart[4 + 8 * struct.unpack_from("<I", chart)[0]:])
    if len(crudo) % REGISTRO:
        raise ValueError("chart normal con largo raro: %d B" % len(crudo))
    return [crudo[i + 2] for i in range(0, len(crudo), REGISTRO) if crudo[i + 3] != 5]


def nota(boton, x, y):
    """21 B: [boton 0 izq / 1 der][tipo 1 = clic][marcas][u16][i16 x][i16 y][float][float][u32]."""
    return struct.pack("<BBBHhhffI", boton, 1, 0, 0, x, y, 0.0, 0.0, 0)


def frases(sid, chart=None):
    """[(nombre, nivel, [notas de 21 B])]. El mismo sid y chart dan siempre lo mismo. Sin chart, posiciones al azar."""
    rnd = random.Random(sid)
    cols = columnas(chart) if chart else []
    orden = {v: i for i, v in enumerate(sorted(set(cols)))}
    salida = []
    for nivel in NIVELES:
        n = 3 + nivel
        for _ in range(FRASES_POR_NIVEL):
            if len(cols) > n:
                a = rnd.randrange(len(cols) - n)
                xs = [orden[v] % len(XS) for v in cols[a:a + n]]
            else:
                xs = [rnd.randrange(len(XS)) for _ in range(n)]
            usadas, notas = set(), []
            for x in xs:                    # la casilla libre mas cercana: dos notas nunca se tapan
                _, _, c, f = min((abs(c - x), rnd.random(), c, f) for c in range(len(XS)) for f in range(len(YS))
                                 if (c, f) not in usadas)
                usadas.add((c, f))
                boton = 1 if nivel >= 4 and rnd.random() < 0.25 else 0
                notas.append(nota(boton, XS[c], YS[f]))
            salida.append(("%03d" % (len(salida) + 1), nivel, notas))
    return salida


def trozos(sid, chart=None):
    """Las frases comprimidas, listas para baile.notas_club: zlib de [3 B indice][0][nivel][0][M][M x 21 B]."""
    salida = [zlib.compress(nombre.encode("ascii") + bytes([0, nivel, 0, len(notas)]) + b"".join(notas), 9)
              for nombre, nivel, notas in frases(sid, chart)]
    if len(salida) > MAX_FRASES or max(map(len, salida)) > MAX_COMPRIMIDA:
        raise ValueError("las frases no entran en los topes del cliente")
    return salida


def probar(sid, chart):
    """Relee lo generado como lo lee el cliente. Devuelve (frases, bytes comprimidos)."""
    lista = trozos(sid, chart)
    assert lista == trozos(sid, chart)
    for i, z in enumerate(lista):
        d = zlib.decompress(z)
        assert d[:4] == b"%03d\0" % (i + 1) and 1 <= d[4] <= 9 and len(d) == 7 + 21 * d[6]
        puntos = [struct.unpack_from("<hh", d, 7 + 21 * j + 5) for j in range(d[6])]
        assert len(set(puntos)) == len(puntos) and all(x in XS and y in YS for x, y in puntos)
    return len(lista), sum(map(len, lista))


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        print("%d frases, %d B comprimidos" % probar(int(sys.argv[2]), f.read()))
