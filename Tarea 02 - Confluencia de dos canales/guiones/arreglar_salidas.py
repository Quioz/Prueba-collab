#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Abre a la atmosfera la parte de las salidas que queda sobre el umbral.

POR QUE. Con el umbral puesto, las salidas conservaban las condiciones del caso
sin umbral: p_rgh con gradiente nulo, que no impone presion atmosferica. Sin ese
desnivel el agua no tiene nada que la empuje a verter sobre la corona, de modo
que el umbral deja de comportarse como un vertedero y actua como un simple
estrechamiento sin salida: el dominio se llena y acaba desaguando por el techo.
En la malla de 0.20 m eso dio un error de continuidad del 72 por ciento.

QUE HACE. Pone en outlet1 y outlet2 las mismas condiciones que ya tiene el techo
(atmosphere), que son las de una frontera abierta al aire:

    U          pressureInletOutletVelocity
    alpha.water inletOutlet con inletValue 0
    p_rgh      prghTotalPressure con p0 = 0

Asi la abertura sobre la corona pasa a ser un vertido libre al aire, que es la
imagen fisica de un vertedero, y de paso aporta la referencia de presion que le
faltaba al problema: el nivel de la lamina en la salida queda anclado a la
atmosfera y, con la cota de la corona, fija la carga aguas arriba.

NO hace falta volver a mallar: solo cambia 0.orig y rehace 0.

Uso:   python3 arreglar_salidas.py CASO
"""
import os
import re
import shutil
import sys

NUEVAS = {
    "U": ["type            pressureInletOutletVelocity;",
          "value           uniform (0 0 0);"],
    "alpha.water": ["type            inletOutlet;",
                    "inletValue      uniform 0;",
                    "value           uniform 0;"],
    "p_rgh": ["type            prghTotalPressure;",
              "p0              uniform 0;",
              "value           uniform 0;"],
}
SALIDAS = ("outlet1", "outlet2")


def bloque(texto, nombre):
    """(inicio, fin) del cuerpo {...} del parche, o None."""
    m = re.search(r"^\s*%s\s*$" % re.escape(nombre), texto, re.M)
    if not m:
        m = re.search(r"\b%s\b\s*(?=\{)" % re.escape(nombre), texto)
        if not m:
            return None
    i = texto.find("{", m.end())
    if i < 0:
        return None
    nivel, j = 0, i
    while j < len(texto):
        if texto[j] == "{":
            nivel += 1
        elif texto[j] == "}":
            nivel -= 1
            if nivel == 0:
                return (i, j + 1)
        j += 1
    return None


def arreglar(ruta, lineas):
    texto = open(ruta).read()
    cambiados = []
    for s in SALIDAS:
        b = bloque(texto, s)
        if not b:
            print("      %-12s no encontrado" % s)
            continue
        i, j = b
        viejo = re.search(r"type\s+([A-Za-z.]+)\s*;", texto[i:j])
        nuevo = "{\n" + "".join("        %s\n" % l for l in lineas) + "    }"
        texto = texto[:i] + nuevo + texto[j:]
        cambiados.append("%s: %s -> %s" % (s, viejo.group(1) if viejo else "?",
                                           lineas[0].split()[1].rstrip(";")))
    if cambiados:
        shutil.copy(ruta, ruta + ".bak")
        open(ruta, "w").write(texto)
    for c in cambiados:
        print("      %s" % c)
    return len(cambiados)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    caso = sys.argv[1]
    base = os.path.join(caso, "0.orig")
    if not os.path.isdir(base):
        base = os.path.join(caso, "0")
        if not os.path.isdir(base):
            raise SystemExit("No encuentro 0.orig ni 0 dentro de %s" % caso)
        print("AVISO: no hay 0.orig, se modifica 0 directamente")

    print("=" * 64)
    print("Salidas abiertas a la atmosfera")
    print("=" * 64)
    print("caso : %s" % caso)
    print("campos en %s:" % base)

    total = 0
    for campo, lineas in NUEVAS.items():
        ruta = os.path.join(base, campo)
        if not os.path.isfile(ruta):
            print("   %-12s NO EXISTE" % campo)
            continue
        print("   %s" % campo)
        total += arreglar(ruta, lineas)

    if total != 6:
        print("")
        print("ATENCION: se esperaban 6 cambios y se hicieron %d." % total)
        print("No lance la corrida; avise y mande los archivos de %s" % base)
        raise SystemExit(1)

    # rehacer la carpeta 0 desde la 0.orig corregida
    if base.endswith("0.orig"):
        cero = os.path.join(caso, "0")
        if os.path.isdir(cero):
            shutil.rmtree(cero)
        shutil.copytree(base, cero)
        print("")
        print("carpeta 0 rehecha desde 0.orig")

    for log in ("log.setFields", "log.foamRun"):
        p = os.path.join(caso, log)
        if os.path.isfile(p):
            os.remove(p)
            print("borrado %s" % log)

    print("")
    print("=" * 64)
    print("CORRECTO: 6 condiciones cambiadas. La malla no se toca.")
    print("Ahora, desde la carpeta del caso:")
    print("   setFields > log.setFields 2>&1")
    print("   tail -3 log.setFields")
    print("   nohup foamRun > log.foamRun 2>&1 &")
    print("=" * 64)


if __name__ == "__main__":
    main()
