#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Anade un umbral de salida a un caso de OpenFOAM de la bifurcacion.

EL PROBLEMA. El caso actual tiene las dos salidas como vertido libre en toda su
altura, de z = 0 hasta el techo. En regimen lento eso no impone ningun control,
y con fondo horizontal tampoco existe calado normal: nada en el planteamiento
fija el nivel del agua. Cada malla acaba en un equilibrio distinto, y por eso
las de 0.20, 0.14 y 0.10 m dieron calados de 2.07, 1.22 y 1.93 m.

LA SOLUCION. Este guion convierte en pared la parte baja de las dos caras de
salida, dejando salida solo por encima de una cota. Hidraulicamente es un
vertedero de pared delgada en la seccion final de cada ramal: el agua tiene que
remontarlo para salir, sobre el se forma calado critico, y ese calado critico es
el control que faltaba. Al estar las dos coronas a la misma cota, los dos
ramales quedan controlados desde el mismo plano de referencia, que es la
configuracion natural cuando ambos vierten al mismo cuerpo de agua.

No cambia el volumen del dominio, solo reparte de otra forma las caras de los
contornos, pero el numero de celdas si varia en torno a un 0.5 %, porque
snappyHexMesh responde a las aristas caracteristicas nuevas del corte. Para que la superficie siga siendo cerrada y sin uniones en T, las
paredes se cortan a la misma cota.

Uso:
    python3 poner_umbral.py CASO_ORIGEN CASO_DESTINO [cota]

La cota por defecto es 0.50 m sobre el fondo. Solo usa la biblioteca estandar.
"""
import math
import os
import shutil
import sys

COTA_POR_DEFECTO = 0.50
SALIDAS = ("outlet1", "outlet2")
# todo lo demas se corta a la misma cota para no dejar uniones en T;
# en el fondo y en la atmosfera, que son horizontales, el corte no hace nada
EXCLUIR_DIRS = {"polyMesh", "postProcessing", "dynamicCode"}
TOL = 1e-9


# --------------------------------------------------------------- lectura del STL
def leer_stl(ruta):
    solidos, nombre, tris, vert = [], None, [], []
    with open(ruta, "r", errors="replace") as fh:
        for linea in fh:
            p = linea.split()
            if not p:
                continue
            if p[0] == "solid":
                nombre, tris = (p[1] if len(p) > 1 else "sin_nombre"), []
            elif p[0] == "vertex":
                vert.append((float(p[1]), float(p[2]), float(p[3])))
            elif p[0] == "endfacet":
                if len(vert) == 3:
                    tris.append(tuple(vert))
                vert = []
            elif p[0] == "endsolid":
                solidos.append((nombre, tris))
                nombre, tris = None, []
    if nombre is not None:
        solidos.append((nombre, tris))
    return solidos


def escribir_stl(ruta, solidos):
    with open(ruta, "w", newline="\n") as fh:
        for nombre, tris in solidos:
            fh.write("solid %s\n" % nombre)
            for t in tris:
                fh.write(" facet normal %.8e %.8e %.8e\n  outer loop\n" % normal(t))
                for v in t:
                    fh.write("   vertex %.8e %.8e %.8e\n" % v)
                fh.write("  endloop\n endfacet\n")
            fh.write("endsolid %s\n" % nombre)


# ------------------------------------------------------------------- geometria
def _cruz(u, w):
    return (u[1] * w[2] - u[2] * w[1],
            u[2] * w[0] - u[0] * w[2],
            u[0] * w[1] - u[1] * w[0])


def normal(t):
    a, b, c = t
    n = _cruz((b[0] - a[0], b[1] - a[1], b[2] - a[2]),
              (c[0] - a[0], c[1] - a[1], c[2] - a[2]))
    m = math.sqrt(sum(x * x for x in n))
    return tuple(x / m for x in n) if m > 0 else n


def area(t):
    a, b, c = t
    n = _cruz((b[0] - a[0], b[1] - a[1], b[2] - a[2]),
              (c[0] - a[0], c[1] - a[1], c[2] - a[2]))
    return 0.5 * math.sqrt(sum(x * x for x in n))


def recortar(t, z, arriba):
    """Parte del triangulo por encima o por debajo del plano z, con el mismo giro."""
    dentro = (lambda v: v[2] >= z - TOL) if arriba else (lambda v: v[2] <= z + TOL)
    poli = []
    for i in range(3):
        p, q = t[i], t[(i + 1) % 3]
        dp, dq = dentro(p), dentro(q)
        if dp:
            poli.append(p)
        if dp != dq and abs(q[2] - p[2]) > 1e-14:
            f = (z - p[2]) / (q[2] - p[2])
            poli.append((p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1]), z))
    limpio = []
    for v in poli:
        if not limpio or max(abs(v[k] - limpio[-1][k]) for k in range(3)) > 1e-12:
            limpio.append(v)
    if len(limpio) > 2 and max(abs(limpio[0][k] - limpio[-1][k]) for k in range(3)) < 1e-12:
        limpio.pop()
    if len(limpio) < 3:
        return []
    tris = [(limpio[0], limpio[i], limpio[i + 1]) for i in range(1, len(limpio) - 1)]
    return [t for t in tris if area(t) > 1e-12]


def comprobar_cerrada(solidos):
    """Cada arista debe aparecer una vez en cada sentido."""
    aristas = {}
    for _, tris in solidos:
        for t in tris:
            for i in range(3):
                p = tuple(round(x, 7) for x in t[i])
                q = tuple(round(x, 7) for x in t[(i + 1) % 3])
                aristas[(p, q)] = aristas.get((p, q), 0) + 1
    malas = sum(1 for (p, q), c in aristas.items()
                if c != 1 or aristas.get((q, p), 0) != 1)
    return len(aristas), malas


def volumen(solidos):
    v = 0.0
    for _, tris in solidos:
        for a, b, c in tris:
            v += (a[0] * (b[1] * c[2] - b[2] * c[1])
                  - a[1] * (b[0] * c[2] - b[2] * c[0])
                  + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    return v


# ------------------------------------------------------------------- el trabajo
def copiar_caso(origen, destino):
    if os.path.abspath(origen) == os.path.abspath(destino):
        raise SystemExit("El destino no puede ser el mismo que el origen.")
    if os.path.exists(destino):
        shutil.rmtree(destino)

    def ignorar(carpeta, nombres):
        fuera = set()
        for n in nombres:
            ruta = os.path.join(carpeta, n)
            if os.path.isdir(ruta):
                if n in EXCLUIR_DIRS or n.startswith("processor"):
                    fuera.add(n)
                elif n not in ("0", "0.orig") and n.replace(".", "", 1).isdigit():
                    fuera.add(n)
            elif n.startswith("log.") or n.endswith((".foam", ".OpenFOAM", ".eMesh")):
                fuera.add(n)
        return fuera

    shutil.copytree(origen, destino, ignore=ignorar)

    # Si el caso de origen ya se habia corrido, su carpeta 0 no contiene
    # condiciones iniciales sino los campos completos de la malla vieja, uno
    # por celda. Al cambiar el numero de celdas, setFields falla con
    # "size N is not equal to the given value of M". Se quita, porque Allrun la
    # vuelve a crear desde 0.orig.
    cero, orig = os.path.join(destino, "0"), os.path.join(destino, "0.orig")
    if os.path.isdir(cero) and os.path.isdir(orig):
        shutil.rmtree(cero)
        print("   se quito la carpeta 0 del caso ya corrido; Allrun la rehara desde 0.orig")


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(2)
    origen, destino = sys.argv[1], sys.argv[2]
    cota = float(sys.argv[3]) if len(sys.argv) > 3 else COTA_POR_DEFECTO

    stl_rel = os.path.join("constant", "geometry", "canal.stl")
    if not os.path.isfile(os.path.join(origen, stl_rel)):
        alt = os.path.join("constant", "triSurface", "canal.stl")
        if os.path.isfile(os.path.join(origen, alt)):
            stl_rel = alt
        else:
            raise SystemExit("No encuentro canal.stl dentro de %s" % origen)

    print("=" * 68)
    print("Umbral de salida a la cota %.2f m" % cota)
    print("=" * 68)
    print("origen  : %s" % origen)
    print("destino : %s" % destino)

    copiar_caso(origen, destino)
    ruta = os.path.join(destino, stl_rel)
    solidos = leer_stl(ruta)

    n_ar, malas = comprobar_cerrada(solidos)
    vol0 = volumen(solidos)
    print("")
    print("superficie original : %d aristas, %d sin pareja, volumen %.4f m3"
          % (n_ar, malas, vol0))
    if malas:
        print("AVISO: la superficie de partida ya venia abierta.")

    antes = {n: sum(area(t) for t in tr) for n, tr in solidos}
    nuevos, a_pared = [], []
    print("")
    for nombre, tris in solidos:
        if nombre in SALIDAS:
            arriba, abajo = [], []
            for t in tris:
                arriba += recortar(t, cota, True)
                abajo += recortar(t, cota, False)
            nuevos.append((nombre, arriba))
            a_pared += abajo
            print("   %-10s %4d triangulos -> %4d de salida + %4d de pared"
                  % (nombre, len(tris), len(arriba), len(abajo)))
        else:
            cortados = []
            for t in tris:
                cortados += recortar(t, cota, True) + recortar(t, cota, False)
            nuevos.append((nombre, cortados))
            if len(cortados) != len(tris):
                print("   %-10s %4d triangulos -> %4d al cortarlos a la misma cota"
                      % (nombre, len(tris), len(cortados)))

    salida = [(n, (tr + a_pared) if n == "walls" else tr) for n, tr in nuevos]
    escribir_stl(ruta, salida)

    despues = {n: sum(area(t) for t in tr) for n, tr in salida}
    n_ar2, malas2 = comprobar_cerrada(salida)
    vol1 = volumen(salida)

    print("")
    print("%-12s %12s %12s %10s" % ("solido", "area antes", "area despues", "cambio"))
    ta = td = 0.0
    for nombre, _ in salida:
        a, b = antes.get(nombre, 0.0), despues.get(nombre, 0.0)
        ta += a
        td += b
        print("%-12s %12.4f %12.4f %10.4f" % (nombre, a, b, b - a))
    print("%-12s %12.4f %12.4f %10.4f" % ("TOTAL", ta, td, td - ta))

    print("")
    print("superficie nueva    : %d aristas, %d sin pareja, volumen %.4f m3"
          % (n_ar2, malas2, vol1))
    ok = (malas2 == 0 and abs(vol1 - vol0) < 1e-6 * max(1.0, abs(vol0))
          and abs(td - ta) < 1e-6 * max(1.0, ta))
    print("")
    if ok:
        print("CORRECTO: superficie cerrada, mismo volumen y misma area total.")
        area_perdida = antes.get("outlet1", 0) - despues.get("outlet1", 0) \
            + antes.get("outlet2", 0) - despues.get("outlet2", 0)
        print("Area de salida convertida en umbral: %.4f m2" % area_perdida)
    else:
        print("ATENCION: la comprobacion no pasa. No malle este caso; avise.")
        raise SystemExit(1)

    print("")
    print("=" * 68)
    print("Caso listo. Para mallarlo y lanzarlo:")
    print("   cd %s && ./Allrun" % destino)
    print("=" * 68)


if __name__ == "__main__":
    main()
