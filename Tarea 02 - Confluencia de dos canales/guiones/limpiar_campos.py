#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deja los campos iniciales de un 0.orig libres de ataduras a una malla.

POR QUE. Un campo de OpenFOAM puede llevar listas de valores de dos sitios muy
distintos, y solo uno de los dos es un problema de verdad:

  internalField  nonuniform List<scalar> 175238 ( ... )
      Un valor por celda. Atado a la malla. Si la malla cambia, setFields y el
      solver fallan con «size N is not equal to the given value of M». No tiene
      arreglo automatico: hay que partir del campo uniforme original.

  boundaryField { inlet { value nonuniform List<vector> 2394 ( ... ) } }
      Un valor por cara del parche. Es solo la semilla con la que arranca la
      condicion de contorno, que la sobrescribe en la primera evaluacion. Se
      puede devolver a «uniform» sin consecuencias: es como lo escribe un caso
      recien generado.

Este guion sustituye las segundas por «uniform <cero>» y se niega a tocar las
primeras, avisando de cuales son.

Uso:   python3 limpiar_campos.py CARPETA        (por ejemplo  caso/0.orig)
"""
import os
import re
import shutil
import sys

CEROS = {
    "scalar": "0",
    "vector": "(0 0 0)",
    "symmTensor": "(0 0 0 0 0 0)",
    "sphericalTensor": "0",
    "tensor": "(0 0 0 0 0 0 0 0 0)",
}


def fin_de_lista(texto, i):
    """Indice justo detras del parentesis que cierra la lista que abre en i."""
    nivel = 0
    while i < len(texto):
        if texto[i] == "(":
            nivel += 1
        elif texto[i] == ")":
            nivel -= 1
            if nivel == 0:
                return i + 1
        i += 1
    return -1


def inicio_boundary(texto):
    m = re.search(r"^boundaryField\s*$", texto, re.M)
    return m.start() if m else len(texto)


def limpiar(ruta):
    texto = open(ruta).read()
    corte = inicio_boundary(texto)

    # 1. internalField atado a la malla: no se toca, se denuncia
    m = re.search(r"internalField\s+nonuniform\s+List<(\w+)>", texto)
    if m and m.start() < corte:
        return None, "internalField nonuniform List<%s>" % m.group(1)

    # 2. listas dentro de boundaryField: a uniforme
    pat = re.compile(r"nonuniform\s+List<(\w+)>\s*\n?\s*\d*\s*(?=\()")
    cambios = []
    while True:
        m = pat.search(texto, corte)
        if not m:
            break
        tipo = m.group(1)
        if tipo not in CEROS:
            return None, "List<%s> desconocida" % tipo
        fin = fin_de_lista(texto, texto.index("(", m.end() - 1))
        if fin < 0:
            return None, "lista sin cerrar"
        resto = re.sub(r"^\s*;", ";", texto[fin:], count=1)
        texto = texto[:m.start()] + "uniform " + CEROS[tipo] + resto
        cambios.append(tipo)
    if cambios:
        shutil.copy(ruta, ruta + ".bak")
        open(ruta, "w").write(texto)
    return len(cambios), None


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    base = sys.argv[1]
    if not os.path.isdir(base):
        raise SystemExit("No existe %s" % base)

    print("=" * 64)
    print("Campos iniciales de %s" % base)
    print("=" * 64)

    malos, total = [], 0
    for nombre in sorted(os.listdir(base)):
        ruta = os.path.join(base, nombre)
        if not os.path.isfile(ruta) or nombre.endswith(".bak"):
            continue
        n, error = limpiar(ruta)
        if error:
            print("   %-18s NO SE PUEDE ARREGLAR: %s" % (nombre, error))
            malos.append(nombre)
        elif n:
            print("   %-18s %d lista(s) de contorno a uniforme" % (nombre, n))
            total += n
        else:
            print("   %-18s ya estaba limpio" % nombre)

    print("")
    if malos:
        print("=" * 64)
        print("PARE. Estos campos llevan un valor por celda de la malla vieja:")
        for m in malos:
            print("   %s" % m)
        print("Hay que partir de su version uniforme original.")
        print("=" * 64)
        raise SystemExit(1)
    print("=" * 64)
    print("CORRECTO: %d lista(s) devueltas a uniforme, ningun campo atado" % total)
    print("=" * 64)


if __name__ == "__main__":
    main()
